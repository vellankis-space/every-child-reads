"""Accuracy benchmark: score scripted recordings with one or more speech profiles and compare
the word marks with the truth derived from ``tests/fixtures/eval/scenarios.yaml``.

    # print the reading script for whoever records the clips
    uv run python scripts/bench_accuracy.py --print-script [--lang te]

    # compare profiles (English candidates, Telugu IndicConformer variants, ...)
    uv run python scripts/bench_accuracy.py --profiles default en_whisper_mms en_parakeet_tdt_ctc \\
        en_parakeet_ctc --lang en --out ../docs/eval_results_en.md

Reports per profile: word agreement and Cohen's kappa with the scripted truth; error detection
(precision / recall / F1 of "this word is an error", what the teacher acts on); false errors on
words that were read correctly; per-mark recall; how often the model abstains (uncertain);
event recall (self-correction, repetition, ...); words-correct error (drives WCPM); latency.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.content import get_content  # noqa: E402
from app.content.passages import freeze_passage  # noqa: E402

EVAL_DIR = ROOT / "tests" / "fixtures" / "eval"
MARKS = ["read", "substituted", "mispronounced", "skipped", "not_reached"]
ERRORS = {"substituted", "mispronounced", "skipped"}
ACTIONS = ("skip", "substitute", "mispronounce", "repeat", "self_correct", "insert", "pause", "stop")


@dataclass
class Truth:
    marks: list[str]
    events: list[list[str]]
    say: list[str] = field(default_factory=list)  # what to say, per word (for the script)
    chatter: str = ""


def load_scenarios(path: Path = EVAL_DIR / "scenarios.yaml") -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)["clips"]


def passage_tokens(content, slug: str):
    lang = slug[:2]
    p = next((p for p in content.seed_passages(lang).passages if p.slug == slug), None)
    if p is None:
        raise SystemExit(f"unknown passage {slug}")
    fz = freeze_passage(content, lang=lang, level=p.level, mode=p.mode, text=p.text, items=p.items)
    return p, fz.tokens


def truth_for(clip: dict, tokens) -> Truth:
    n = len(tokens)
    marks = ["read"] * n
    events: list[list[str]] = [[] for _ in range(n)]
    say = [t.surface for t in tokens]
    chatter = ""
    stop_at = n
    for act in clip.get("do", []) or []:
        if "chatter" in act:
            chatter = act["chatter"]
            continue
        i = int(act["at"])
        kind = next((k for k in ACTIONS if k in act), None)
        if kind == "skip":
            marks[i], say[i] = "skipped", f"(skip {tokens[i].surface})"
        elif kind == "substitute":
            marks[i], say[i] = "substituted", f"«{act[kind]}»"
        elif kind == "mispronounce":
            marks[i], say[i] = "mispronounced", f"«{act[kind]}»"
        elif kind == "repeat":
            events[i].append("repetition")
            say[i] = f"{tokens[i].surface} {tokens[i].surface}"
        elif kind == "self_correct":
            events[i].append("self_correction")
            say[i] = f"«{act[kind]}»… {tokens[i].surface}"
        elif kind == "insert":
            events[i].append("insertion")
            say[i] = f"«{act[kind]}» {tokens[i].surface}"
        elif kind == "pause":
            events[i].append("hesitation")
            say[i] = f"(wait {act[kind]} s) {tokens[i].surface}"
        elif kind == "stop":
            stop_at = min(stop_at, i)
    for i in range(stop_at, n):
        marks[i], events[i] = "not_reached", []
    say = say[:stop_at]
    return Truth(marks, events, say, chatter)


def print_script(content, lang: str | None) -> None:
    for clip in load_scenarios():
        if lang and not clip["passage"].startswith(lang):
            continue
        p, tokens = passage_tokens(content, clip["passage"])
        tr = truth_for(clip, tokens)
        print(f"## {clip['id']}  ({clip['passage']}, {p.mode})")
        if clip.get("note"):
            print(f"   note: {clip['note']}")
        print("   numbered: " + "  ".join(f"{t.index}:{t.surface}" for t in tokens))
        print("   SAY:      " + "  ".join(tr.say) + (f"   …then say: «{tr.chatter}»" if tr.chatter else ""))
        print(f"   file:     backend/tests/fixtures/eval/{clip['passage'][:2]}/{clip['id']}.wav\n")


def kappa(pairs: list[tuple[str, str]]) -> float:
    if not pairs:
        return float("nan")
    n = len(pairs)
    po = sum(1 for a, b in pairs if a == b) / n
    ta, pb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ta[k] * pb.get(k, 0) for k in ta) / (n * n)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def evaluate(profile: str, clips: list[dict], content, lang: str | None, audio_dir: Path = EVAL_DIR) -> dict | None:
    from app.scoring import score_reading
    from app.scoring.letters import score_letters
    from app.speech.audio import load_wav
    from app.speech.registry import SpeechRegistry

    reg = SpeechRegistry(profile)
    pairs: list[tuple[str, str]] = []
    ev_hit = Counter()
    ev_total = Counter()
    correct_err: list[int] = []
    lat: list[float] = []
    per_clip: list[str] = []
    for clip in clips:
        clip_lang = clip["passage"][:2]
        if lang and clip_lang != lang:
            continue
        wav = audio_dir / clip_lang / f"{clip['id']}.wav"
        if not wav.exists():
            continue
        p, tokens = passage_tokens(content, clip["passage"])
        tr = truth_for(clip, tokens)
        audio = load_wav(str(wav))
        t0 = time.perf_counter()
        if p.mode == "item_check":
            out = score_letters(audio, tokens, lang=clip_lang, content=content, registry=reg)
        else:
            out = score_reading(
                audio, tokens, lang=clip_lang, level=p.level, mode=p.mode, content=content, registry=reg
            )
        lat.append(time.perf_counter() - t0)
        pred = [w.mark for w in out.words] if out.words else ["not_reached"] * len(tokens)
        pred_events = [w.detail.get("events", []) for w in out.words] if out.words else [[]] * len(tokens)
        if out.status != "done":
            per_clip.append(f"| {clip['id']} | {out.status}: {out.reason} | | |")
        clip_pairs = list(zip(tr.marks, pred, strict=True))
        pairs += clip_pairs
        for t_ev, p_ev in zip(tr.events, pred_events, strict=True):
            for e in t_ev:
                ev_total[e] += 1
                ev_hit[e] += int(e in p_ev)
        correct_err.append(sum(1 for m in pred if m == "read") - sum(1 for m in tr.marks if m == "read"))
        agree = sum(1 for a, b in clip_pairs if a == b) / max(len(clip_pairs), 1)
        wrong = [f"{tokens[i].surface}:{a}→{b}" for i, (a, b) in enumerate(clip_pairs) if a != b]
        per_clip.append(f"| {clip['id']} | {agree:.0%} | {lat[-1]:.1f}s | {' '.join(wrong[:8])} |")
    if not pairs:
        return None

    n = len(pairs)
    agree = sum(1 for a, b in pairs if a == b) / n
    uncertain = sum(1 for _, b in pairs if b == "uncertain") / n
    # error detection: truth error vs predicted error (uncertain = not flagged)
    tp = sum(1 for a, b in pairs if a in ERRORS and b in ERRORS)
    fp = sum(1 for a, b in pairs if a not in ERRORS and b in ERRORS)
    fn = sum(1 for a, b in pairs if a in ERRORS and b not in ERRORS)
    prec = tp / (tp + fp) if tp + fp else float("nan")
    rec = tp / (tp + fn) if tp + fn else float("nan")
    f1 = 2 * prec * rec / (prec + rec) if tp else 0.0
    read_words = [b for a, b in pairs if a == "read"]
    false_err = sum(1 for b in read_words if b in ERRORS) / max(len(read_words), 1)
    per_mark = {}
    by_truth: dict[str, Counter] = defaultdict(Counter)
    for a, b in pairs:
        by_truth[a][b] += 1
    for m in MARKS:
        tot = sum(by_truth[m].values())
        per_mark[m] = (by_truth[m][m] / tot, tot) if tot else (float("nan"), 0)
    return {
        "profile": profile,
        "words": n,
        "agreement": agree,
        "kappa": kappa(pairs),
        "err_precision": prec,
        "err_recall": rec,
        "err_f1": f1,
        "false_error_rate": false_err,
        "uncertain": uncertain,
        "per_mark": per_mark,
        "confusion": by_truth,
        "events": {e: (ev_hit[e], ev_total[e]) for e in ev_total},
        "words_correct_mae": sum(abs(x) for x in correct_err) / len(correct_err),
        "latency_mean": sum(lat) / len(lat),
        "latency_max": max(lat),
        "clips": per_clip,
    }


def render(results: list[dict]) -> str:
    out = [
        "| profile | words | agree | kappa | error P / R / F1 | false errors | uncertain "
        "| words-correct MAE | latency mean / max |"
    ]
    out.append("|---|---|---|---|---|---|---|---|---|")
    for r in results:
        out.append(
            f"| {r['profile']} | {r['words']} | {r['agreement']:.1%} | {r['kappa']:.2f} | "
            f"{r['err_precision']:.2f} / {r['err_recall']:.2f} / {r['err_f1']:.2f} | {r['false_error_rate']:.1%} | "
            f"{r['uncertain']:.1%} | {r['words_correct_mae']:.1f} | "
            f"{r['latency_mean']:.1f}s / {r['latency_max']:.1f}s |"
        )
    for r in results:
        out.append(f"\n### {r['profile']}\n")
        out.append(
            "Recall per true mark: " + ", ".join(f"{m} {v[0]:.0%} (n={v[1]})" for m, v in r["per_mark"].items() if v[1])
        )
        if r["events"]:
            out.append("\nEvents found: " + ", ".join(f"{e} {h}/{t}" for e, (h, t) in r["events"].items()))
        out.append("\nConfusion (rows = truth):\n")
        cols = [*MARKS, "uncertain"]
        out.append("| truth \\ predicted | " + " | ".join(cols) + " |")
        out.append("|---|" + "---|" * len(cols))
        for m in MARKS:
            out.append(f"| {m} | " + " | ".join(str(r["confusion"][m][c]) for c in cols) + " |")
        out.append("\n| clip | agree | time | disagreements (word:truth→predicted) |\n|---|---|---|---|")
        out += r["clips"]
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profiles", nargs="*", default=["default"])
    ap.add_argument("--lang", choices=["te", "en"])
    ap.add_argument("--print-script", action="store_true")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--audio-dir", type=Path, default=EVAL_DIR, help="folder with <lang>/<clip id>.wav")
    args = ap.parse_args()
    logging.basicConfig(level=logging.WARNING)
    content = get_content()
    if args.print_script:
        print_script(content, args.lang)
        return
    clips = load_scenarios()
    results = [r for p in args.profiles if (r := evaluate(p, clips, content, args.lang, args.audio_dir)) is not None]
    if not results:
        raise SystemExit(f"no recordings found under {EVAL_DIR}/<lang>/ - run with --print-script first")
    report = render(results)
    print(report)
    if args.out:
        args.out.write_text(report + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
