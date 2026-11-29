"""Measure per-stage latency of the scoring pipeline on real clips.

Usage:
    uv run python scripts/bench_latency.py --lang te --passage te-story-kaki-1 clip1.wav [clip2.wav ...]
    uv run python scripts/bench_latency.py --lang en --passage en-paragraph-kite-1 --profile aligner_only clip.wav

Prints ASR / align / score timings, marks summary and the decision inputs (WCPM, accuracy).
Use the output to pick fp16 / probe length / profile before Demo Day (plan step T3).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.content import get_content  # noqa: E402
from app.content.passages import freeze_passage  # noqa: E402
from app.scoring import score_reading  # noqa: E402
from app.speech.audio import load_wav  # noqa: E402
from app.speech.registry import SpeechRegistry  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("clips", nargs="+")
    parser.add_argument("--lang", required=True, choices=["te", "en"])
    parser.add_argument("--passage", required=True, help="slug from content/passages/<lang>.yaml")
    parser.add_argument("--profile", default=None)
    args = parser.parse_args()

    content = get_content()
    seed = next(p for p in content.seed_passages(args.lang).passages if p.slug == args.passage)
    frozen = freeze_passage(content, lang=args.lang, level=seed.level, mode=seed.mode, text=seed.text, items=seed.items)
    registry = SpeechRegistry(args.profile)
    print("warmup:", registry.warmup()["timings"])

    for clip_path in args.clips:
        clip = load_wav(clip_path)
        out = score_reading(
            clip,
            frozen.tokens,
            lang=args.lang,
            level=seed.level,
            mode=seed.mode,
            content=content,
            registry=registry,
        )
        marks = {}
        for w in out.words:
            marks[w.mark] = marks.get(w.mark, 0) + 1
        print(f"\n== {clip_path}  ({clip.duration:.1f}s)")
        print("status:", out.status, out.reason or "")
        print("latencies:", out.latencies)
        print("quality:", out.quality)
        print("marks:", marks)
        if out.outcome:
            o = out.outcome
            print(f"wcpm={o.wcpm} accuracy={o.accuracy} passed={o.passed} level={o.level} suggestion={o.suggestion}")
        if out.transcript:
            print("transcript:", out.transcript[:300])


if __name__ == "__main__":
    main()
