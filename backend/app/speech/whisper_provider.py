"""English ASR with Whisper (transformers pipeline, word timestamps, auto device)."""

from __future__ import annotations

import logging

import numpy as np

from .base import SAMPLE_RATE, ProviderInfo, Transcript, TranscriptWord
from .device import torch_device

log = logging.getLogger(__name__)

LANG_NAMES = {"en": "english", "te": "telugu"}


class WhisperTranscriber:
    kind = "whisper"

    def __init__(
        self,
        name: str,
        model: str = "openai/whisper-large-v3-turbo",
        lang: str = "en",
        chunk_seconds: int = 30,
        **_: object,
    ):
        self.name = name
        self.model_id = model
        self.lang = lang
        self.chunk_seconds = chunk_seconds
        self.device = "cpu"
        self._pipe = None

    def load(self) -> None:
        if self._pipe is not None:
            return
        import torch
        from transformers import pipeline

        self.device = torch_device()
        dtype = torch.float16 if self.device in {"cuda", "mps"} else torch.float32
        kwargs = {"model": self.model_id, "device": self.device}
        try:
            self._pipe = pipeline("automatic-speech-recognition", dtype=dtype, **kwargs)
        except TypeError:  # older transformers spelling
            self._pipe = pipeline("automatic-speech-recognition", torch_dtype=dtype, **kwargs)
        log.info("Whisper %s loaded on %s", self.model_id, self.device)

    def info(self) -> ProviderInfo:
        return ProviderInfo(self.name, self.kind, self.model_id, self.device, self._pipe is not None)

    def transcribe(self, audio: np.ndarray, sr: int, lang: str) -> Transcript:
        self.load()
        assert self._pipe is not None
        if sr != SAMPLE_RATE:
            from .audio import resample

            audio = resample(audio, sr, SAMPLE_RATE)
        out = self._pipe(
            {"raw": np.ascontiguousarray(audio, dtype=np.float32), "sampling_rate": SAMPLE_RATE},
            return_timestamps="word",
            chunk_length_s=self.chunk_seconds,
            generate_kwargs={"language": LANG_NAMES.get(lang, "english"), "task": "transcribe"},
        )
        words: list[TranscriptWord] = []
        for ch in out.get("chunks", []) or []:
            text = (ch.get("text") or "").strip()
            if not text:
                continue
            ts = ch.get("timestamp") or (None, None)
            words.append(TranscriptWord(text, ts[0], ts[1]))
        return Transcript((out.get("text") or "").strip(), words, lang, self.name)
