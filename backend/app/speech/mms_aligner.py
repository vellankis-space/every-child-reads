"""Forced alignment with Meta MMS (wav2vec2-300M CTC) via transformers + torchaudio.

Re-implements the algorithm of ``ctc-forced-aligner`` (uroman romanisation, ``<star>``
tokens, windowed emissions, CTC forced alignment, per-word mean probability) without its
C++ extension so it installs cleanly on macOS / Linux / Windows.

Licence note: the MMS weights are CC-BY-NC 4.0 — fine for the demo, to be replaced by the
native-script IndicConformer CTC aligner (MIT) before any procurement/scale deployment.
"""

from __future__ import annotations

import logging
import math
import re
from dataclasses import dataclass

import numpy as np

from .base import SAMPLE_RATE, AlignmentError, ProviderInfo, WordSpan
from .device import torch_device

log = logging.getLogger(__name__)

ISO3 = {"te": "tel", "en": "eng"}
STAR = "<star>"


@dataclass
class _Segment:
    label: str
    start: int
    end: int


def _normalize_uroman(text: str) -> str:
    text = text.lower()
    text = re.sub("([^a-z' ])", " ", text)
    text = re.sub(" +", " ", text)
    return text.strip()


class MMSAligner:
    kind = "mms_aligner"

    def __init__(
        self,
        name: str = "mms",
        model: str = "MahmoudAshraf/mms-300m-1130-forced-aligner",
        dtype: str = "auto",
        window_seconds: int = 30,
        context_seconds: int = 2,
        star_frequency: str = "segment",
        **_: object,
    ):
        self.name = name
        self.model_id = model
        self.dtype_name = dtype
        self.window_seconds = window_seconds
        self.context_seconds = context_seconds
        self.star_frequency = star_frequency
        self.device = "cpu"
        self._model = None
        self._tokenizer = None
        self._uroman = None
        self._dictionary: dict[str, int] = {}
        self._blank_id = 0
        self._star_id = 0

    # -- lifecycle -------------------------------------------------------------------------
    def load(self) -> None:
        if self._model is not None:
            return
        import torch
        from transformers import AutoModelForCTC, AutoTokenizer
        from uroman import Uroman

        self.device = torch_device()
        if self.dtype_name == "auto":
            dtype = torch.float16 if self.device == "cuda" else torch.float32
        else:
            dtype = getattr(torch, self.dtype_name)
        try:
            model = AutoModelForCTC.from_pretrained(self.model_id, dtype=dtype)
        except TypeError:  # transformers < 4.56 spelling
            model = AutoModelForCTC.from_pretrained(self.model_id, torch_dtype=dtype)
        self._model = model.to(self.device).eval()
        self._tokenizer = AutoTokenizer.from_pretrained(self.model_id, word_delimiter_token=None)
        self._uroman = Uroman()
        vocab = {k.lower(): v for k, v in self._tokenizer.get_vocab().items()}
        vocab[STAR] = len(vocab)
        self._dictionary = vocab
        self._star_id = vocab[STAR]
        self._blank_id = vocab.get("<blank>", self._tokenizer.pad_token_id)
        log.info("MMS aligner loaded on %s (%s)", self.device, self.model_id)

    def info(self) -> ProviderInfo:
        return ProviderInfo(
            self.name,
            self.kind,
            self.model_id,
            self.device,
            self._model is not None,
            extra={"star_frequency": self.star_frequency, "window_seconds": self.window_seconds},
        )

    # -- helpers ---------------------------------------------------------------------------
    def _romanize(self, word: str, lang: str) -> str:
        assert self._uroman is not None
        rom = self._uroman.romanize_string(word, lcode=ISO3.get(lang))
        rom = " ".join(rom.strip())
        rom = re.sub(r"\s+", " ", rom).strip()
        rom = _normalize_uroman(rom)
        # keep only characters the model knows, so token letters == alignment segments
        chars = [c for c in rom.split(" ") if c in self._dictionary]
        return " ".join(chars)

    def _emissions(self, audio: np.ndarray):
        import torch

        assert self._model is not None
        waveform = torch.from_numpy(np.ascontiguousarray(audio, dtype=np.float32)).to(
            self._model.device, self._model.dtype
        )
        ratio = self._model.config.inputs_to_logits_ratio  # 320 for wav2vec2
        window = int(self.window_seconds * SAMPLE_RATE)
        context = int(self.context_seconds * SAMPLE_RATE)
        context_frames = context // ratio
        window_frames = window // ratio
        if waveform.size(0) < window:
            extension = 0
            context = 0
            batch = waveform.unsqueeze(0)
        else:
            extension = math.ceil(waveform.size(0) / window) * window - waveform.size(0)
            padded = torch.nn.functional.pad(waveform, (context, context + extension))
            batch = padded.unfold(0, window + 2 * context, window)
        outs = []
        with torch.inference_mode():
            for i in range(0, batch.size(0), 4):
                outs.append(self._model(batch[i : i + 4]).logits)
        emissions = torch.cat(outs, dim=0)
        if context > 0:
            emissions = emissions[:, context_frames : context_frames + window_frames]
        emissions = emissions.flatten(0, 1)
        if extension > 0:
            emissions = emissions[: -(extension // ratio)]
        emissions = torch.log_softmax(emissions.float(), dim=-1)
        emissions = torch.cat([emissions, torch.zeros(emissions.size(0), 1, device=emissions.device)], 1)
        stride_ms = ratio * 1000 / SAMPLE_RATE
        return emissions.cpu(), stride_ms

    @staticmethod
    def _merge_repeats(path: list[int], idx_to_token: dict[int, str]) -> list[_Segment]:
        segments: list[_Segment] = []
        i1 = 0
        while i1 < len(path):
            i2 = i1
            while i2 < len(path) and path[i1] == path[i2]:
                i2 += 1
            segments.append(_Segment(idx_to_token[path[i1]], i1, i2 - 1))
            i1 = i2
        return segments

    @staticmethod
    def _spans(tokens: list[str], segments: list[_Segment], blank: str) -> list[list[_Segment]]:
        """Group non-blank segments into one span per token (ctc-forced-aligner's get_spans)."""
        ltr_idx = 0
        tok_idx = 0
        intervals: list[tuple[int, int]] = []
        start = 0
        for seg_idx, seg in enumerate(segments):
            if tok_idx == len(tokens):
                break
            if seg.label == blank:
                continue
            letters = tokens[tok_idx].split(" ")
            if seg.label != letters[ltr_idx]:
                raise AlignmentError(f"alignment desync: {seg.label!r} != {letters[ltr_idx]!r}")
            if ltr_idx == 0:
                start = seg_idx
            if ltr_idx == len(letters) - 1:
                ltr_idx = 0
                tok_idx += 1
                intervals.append((start, seg_idx))
                while tok_idx < len(tokens) and len(tokens[tok_idx]) == 0:
                    intervals.append((seg_idx, seg_idx))
                    tok_idx += 1
            else:
                ltr_idx += 1
        spans: list[list[_Segment]] = []
        for idx, (s, e) in enumerate(intervals):
            span = segments[s : e + 1]
            if s > 0 and segments[s - 1].label == blank:
                prev = segments[s - 1]
                pad_start = prev.start if idx == 0 else (prev.start + prev.end) // 2
                span = [_Segment(blank, pad_start, span[0].start)] + span
            if e + 1 < len(segments) and segments[e + 1].label == blank:
                nxt = segments[e + 1]
                pad_end = nxt.end if idx == len(intervals) - 1 else (nxt.start + nxt.end) // 2
                span = span + [_Segment(blank, span[-1].end, pad_end)]
            spans.append(span)
        return spans

    # -- public ----------------------------------------------------------------------------
    def align(self, audio: np.ndarray, sr: int, tokens: list[str], lang: str) -> list[WordSpan]:
        import torch
        import torchaudio.functional as taf

        self.load()
        if sr != SAMPLE_RATE:
            from .audio import resample

            audio = resample(audio, sr, SAMPLE_RATE)
        if not tokens:
            return []

        roman = [self._romanize(t, lang) for t in tokens]
        alignable = [i for i, r in enumerate(roman) if r]
        if not alignable:
            raise AlignmentError("no alignable characters in reference")

        if self.star_frequency == "segment":
            starred: list[str] = []
            for i in alignable:
                starred.extend([STAR, roman[i]])
        elif self.star_frequency == "edges":
            starred = [STAR, *[roman[i] for i in alignable], STAR]
        else:
            starred = [roman[i] for i in alignable]

        target_ids = [self._dictionary[c] for c in " ".join(starred).split(" ") if c in self._dictionary]
        emissions, stride_ms = self._emissions(audio)
        n_frames = emissions.shape[0]
        repeats = sum(1 for a, b in zip(target_ids, target_ids[1:], strict=False) if a == b)
        if n_frames < len(target_ids) + repeats:
            raise AlignmentError(f"audio too short for text ({n_frames} frames for {len(target_ids)} targets)")

        targets = torch.tensor([target_ids], dtype=torch.int32)
        path, frame_scores = taf.forced_align(emissions.unsqueeze(0), targets, blank=self._blank_id)
        path_list = path[0].tolist()
        probs = frame_scores[0].exp().numpy()
        idx_to_token = {v: k for k, v in self._dictionary.items()}
        segments = self._merge_repeats(path_list, idx_to_token)
        spans = self._spans(starred, segments, idx_to_token[self._blank_id])

        results: dict[int, WordSpan] = {}
        starred_token_positions = [k for k, t in enumerate(starred) if t != STAR]
        for ref_i, pos in zip(alignable, starred_token_positions, strict=True):
            if pos >= len(spans):
                break
            span = spans[pos]
            f0, f1 = span[0].start, span[-1].end + 1
            score = float(np.mean(probs[f0:f1])) if f1 > f0 else 0.0
            results[ref_i] = WordSpan(
                ref_i, tokens[ref_i], round(f0 * stride_ms / 1000, 3), round(f1 * stride_ms / 1000, 3), round(score, 4)
            )
        return [results.get(i, WordSpan(i, tokens[i], None, None, 0.0)) for i in range(len(tokens))]
