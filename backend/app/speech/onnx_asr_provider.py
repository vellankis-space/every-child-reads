"""ASR via ``onnx-asr`` (IndicConformer / SraVaani / other ONNX exports).

Runs on CPU, CoreML (Apple Silicon), CUDA or TensorRT depending on the onnxruntime build.
Long audio is cut at quiet points into chunks of ``max_chunk_seconds`` (model limit ~30 s).
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np

from ..config import get_settings
from .audio import AudioClip, chunk_boundaries
from .base import SAMPLE_RATE, ProviderInfo, Transcript, TranscriptWord
from .device import onnx_providers

log = logging.getLogger(__name__)

WORD_MARKERS = ("\u2581", " ")  # sentencepiece word boundary / explicit space tokens


def onnx_local_dir(model: str, quantization: str | None = None) -> Path:
    """Local folder for an onnx-asr model, one per quantization.

    onnx-asr treats an existing folder as offline, so fp32 and int8 builds of the same repo must not
    share one: the second would never be downloaded. fp32 keeps the original, unsuffixed path.
    """
    safe = model.replace("/", "__")
    if quantization:
        safe = f"{safe}--{quantization}"
    return get_settings().models_dir / "onnx" / safe


def tokens_to_words(
    tokens: list[str], timestamps: list[float] | None, logprobs: list[float] | None, end_pad: float = 0.08
) -> list[TranscriptWord]:
    """Group sub-word tokens into words using boundary markers (▁) or whitespace tokens."""
    words: list[TranscriptWord] = []
    cur = ""
    cur_start: float | None = None
    cur_end: float | None = None
    cur_lp: list[float] = []

    def flush() -> None:
        nonlocal cur, cur_start, cur_end, cur_lp
        if cur.strip():
            conf = float(np.exp(np.mean(cur_lp))) if cur_lp else None
            words.append(TranscriptWord(cur.strip(), cur_start, cur_end, conf))
        cur, cur_start, cur_end, cur_lp = "", None, None, []

    for i, tok in enumerate(tokens):
        ts = timestamps[i] if timestamps and i < len(timestamps) else None
        lp = logprobs[i] if logprobs and i < len(logprobs) else None
        starts_word = tok.startswith(WORD_MARKERS) or tok in WORD_MARKERS
        piece = tok.lstrip("\u2581").strip()
        if starts_word:
            flush()
        if not piece:
            continue
        if cur_start is None and ts is not None:
            cur_start = float(ts)
        if ts is not None:
            cur_end = float(ts) + end_pad
        if lp is not None:
            cur_lp.append(float(lp))
        cur += piece
    flush()
    return words


class OnnxAsrTranscriber:
    kind = "onnx_asr"

    def __init__(
        self,
        name: str,
        model: str,
        lang: str,
        quantization: str | None = None,
        max_chunk_seconds: float = 25.0,
        **_: object,
    ):
        self.name = name
        self.model_id = model
        self.lang = lang
        self.quantization = quantization
        self.max_chunk_seconds = max_chunk_seconds
        self.providers: list[str] = []
        self._model = None

    def _local_dir(self) -> Path:
        return onnx_local_dir(self.model_id, self.quantization)

    def load(self) -> None:
        if self._model is not None:
            return
        import onnx_asr

        self.providers = onnx_providers()
        path = self._local_dir()
        path.parent.mkdir(parents=True, exist_ok=True)
        self._model = onnx_asr.load_model(
            self.model_id,
            str(path),
            quantization=self.quantization,
            providers=self.providers,
        ).with_timestamps()
        log.info("onnx-asr model %s loaded with providers %s", self.model_id, self.providers)

    def info(self) -> ProviderInfo:
        return ProviderInfo(
            self.name,
            self.kind,
            self.model_id,
            ",".join(self.providers),
            self._model is not None,
            extra={"quantization": self.quantization, "lang": self.lang},
        )

    def transcribe(self, audio: np.ndarray, sr: int, lang: str) -> Transcript:
        self.load()
        assert self._model is not None
        clip = AudioClip(np.ascontiguousarray(audio, dtype=np.float32), sr)
        if sr != SAMPLE_RATE:
            from .audio import resample

            clip = AudioClip(resample(clip.samples, sr, SAMPLE_RATE), SAMPLE_RATE)
        all_words: list[TranscriptWord] = []
        texts: list[str] = []
        for start, end in chunk_boundaries(clip, self.max_chunk_seconds):
            part = clip.slice(start, end)
            if part.duration < 0.2:
                continue
            res = self._model.recognize(part.samples, sample_rate=SAMPLE_RATE)
            text = getattr(res, "text", str(res)) or ""
            tokens = getattr(res, "tokens", None)
            stamps = getattr(res, "timestamps", None)
            lps = getattr(res, "logprobs", None)
            if tokens:
                words = tokens_to_words(list(tokens), list(stamps) if stamps else None, list(lps) if lps else None)
            else:  # no token info: distribute words evenly across the chunk
                ws = text.split()
                step = part.duration / max(len(ws), 1)
                words = [TranscriptWord(w, i * step, (i + 1) * step) for i, w in enumerate(ws)]
            for w in words:
                if w.start is not None:
                    w.start = round(w.start + start, 3)
                if w.end is not None:
                    w.end = round(w.end + start, 3)
            all_words.extend(words)
            texts.append(text.strip())
        return Transcript(" ".join(t for t in texts if t), all_words, lang, self.name)
