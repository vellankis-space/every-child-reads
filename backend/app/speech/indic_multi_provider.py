"""ASR with AI4Bharat IndicConformer-600M-multilingual (MIT, gated on Hugging Face).

One hybrid CTC/RNN-T model for 22 Indian languages; the strongest open-weight model on
IndicVoices. It is loaded through the model repo's own code (``trust_remote_code``), so pin
``revision`` in ``content/speech.yaml`` once downloaded.

One-time setup: accept the model's terms on its Hugging Face page, ``huggingface-cli login``,
then ``uv run python ../scripts/download_models.py --profile indic600``.

The model returns text only. Word timings come from the CTC aligner, which re-times every
heard word against the audio (``scoring/verify.hyp_timings``); here words are spread evenly
over their chunk as a placeholder.
"""

from __future__ import annotations

import logging

import numpy as np

from .audio import AudioClip, chunk_boundaries
from .base import SAMPLE_RATE, ProviderInfo, Transcript, TranscriptWord
from .device import torch_device

log = logging.getLogger(__name__)


class IndicMultiTranscriber:
    kind = "indic_multi"

    def __init__(
        self,
        name: str,
        model: str = "ai4bharat/indic-conformer-600m-multilingual",
        lang: str = "te",
        decoding: str = "ctc",
        revision: str | None = None,
        max_chunk_seconds: float = 25.0,
        **_: object,
    ):
        self.name = name
        self.model_id = model
        self.lang = lang
        self.decoding = decoding
        self.revision = revision
        self.max_chunk_seconds = max_chunk_seconds
        self.device = "cpu"
        self._model = None

    def load(self) -> None:
        if self._model is not None:
            return
        from transformers import AutoModel

        self.device = torch_device()
        model = AutoModel.from_pretrained(self.model_id, trust_remote_code=True, revision=self.revision)
        try:
            model = model.to(self.device)
        except Exception:  # the remote code may manage its own (onnx) sessions
            self.device = "cpu"
        if hasattr(model, "eval"):
            model.eval()
        self._model = model
        log.info("IndicConformer-600M loaded (%s, %s decoding)", self.model_id, self.decoding)

    def info(self) -> ProviderInfo:
        return ProviderInfo(
            self.name,
            self.kind,
            self.model_id,
            self.device,
            self._model is not None,
            extra={"lang": self.lang, "decoding": self.decoding, "revision": self.revision},
        )

    def _recognize(self, samples: np.ndarray) -> str:
        import torch

        assert self._model is not None
        wav = torch.from_numpy(np.ascontiguousarray(samples, dtype=np.float32))[None, :]
        with torch.inference_mode():
            out = self._model(wav, self.lang, self.decoding)
        if isinstance(out, (list, tuple)):
            out = out[0] if out else ""
        return str(out or "").strip()

    def transcribe(self, audio: np.ndarray, sr: int, lang: str) -> Transcript:
        self.load()
        clip = AudioClip(np.ascontiguousarray(audio, dtype=np.float32), sr)
        if sr != SAMPLE_RATE:
            from .audio import resample

            clip = AudioClip(resample(clip.samples, sr, SAMPLE_RATE), SAMPLE_RATE)
        words: list[TranscriptWord] = []
        texts: list[str] = []
        for start, end in chunk_boundaries(clip, self.max_chunk_seconds):
            part = clip.slice(start, end)
            if part.duration < 0.2:
                continue
            text = self._recognize(part.samples)
            ws = text.split()
            step = part.duration / max(len(ws), 1)
            words += [
                TranscriptWord(w, round(start + i * step, 3), round(start + (i + 1) * step, 3))
                for i, w in enumerate(ws)
            ]
            texts.append(text)
        return Transcript(" ".join(t for t in texts if t), words, lang, self.name)
