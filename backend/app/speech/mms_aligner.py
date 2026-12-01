"""CTC aligner on Meta MMS (wav2vec2-300M) over uroman letters - used for English.

Telugu uses the IndicConformer CTC aligner instead (``OnnxCtcAligner``): uroman romanisation
merges contrasts such as ట/త, డ/ద, ళ/ల and aspiration, so MMS cannot tell those apart.

Licence note: the MMS weights are CC-BY-NC 4.0 (demo use only).
"""

from __future__ import annotations

import logging
import re

import numpy as np

from .base import SAMPLE_RATE
from .ctc_aligner import CtcAlignerBase, _fit_frames
from .device import torch_device

log = logging.getLogger(__name__)

ISO3 = {"te": "tel", "en": "eng"}


def _normalize_uroman(text: str) -> str:
    text = text.lower()
    text = re.sub("([^a-z' ])", " ", text)
    text = re.sub(" +", " ", text)
    return text.strip()


class MMSAligner(CtcAlignerBase):
    kind = "mms_aligner"

    def __init__(
        self,
        name: str = "mms",
        model: str = "MahmoudAshraf/mms-300m-1130-forced-aligner",
        dtype: str = "auto",
        window_seconds: int = 30,
        context_seconds: int = 2,
        star_logprob: float = -3.0,
        pad_s: float = 0.12,
        **_: object,
    ):
        super().__init__(star_logprob, pad_s)
        self.name = name
        self.model_id = model
        self.dtype_name = dtype
        self.window_seconds = window_seconds
        self.context_seconds = context_seconds
        self._model = None
        self._tokenizer = None
        self._uroman = None
        self._dictionary: dict[str, int] = {}

    @property
    def loaded(self) -> bool:
        return self._model is not None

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
        self._dictionary = {k.lower(): v for k, v in self._tokenizer.get_vocab().items()}
        self.blank_id = self._dictionary.get("<blank>", self._tokenizer.pad_token_id)
        log.info("MMS aligner loaded on %s (%s)", self.device, self.model_id)

    def encode(self, word: str, lang: str) -> list[int]:
        self.load()
        assert self._uroman is not None
        rom = self._uroman.romanize_string(word, lcode=ISO3.get(lang))
        rom = _normalize_uroman(" ".join(rom.strip()))
        return [self._dictionary[c] for c in rom.split(" ") if c in self._dictionary]

    def log_probs(self, audio: np.ndarray) -> tuple[np.ndarray, float]:
        """Windowed emissions. Each window is run with ``context_seconds`` either side and exactly
        the window's own frames are kept, so long recordings stay on one 20 ms time base."""
        import torch

        assert self._model is not None
        ratio = int(self._model.config.inputs_to_logits_ratio)  # 320 samples = 20 ms
        frame_s = ratio / SAMPLE_RATE
        window = int(self.window_seconds * SAMPLE_RATE)
        context = int(self.context_seconds * SAMPLE_RATE)
        total_frames = int(np.ceil(len(audio) / ratio))
        parts: list[np.ndarray] = []
        with torch.inference_mode():
            for start in range(0, len(audio), window):
                end = min(len(audio), start + window)
                a = max(0, start - context)
                b = min(len(audio), end + context)
                x = torch.from_numpy(np.ascontiguousarray(audio[a:b])).to(self._model.device, self._model.dtype)
                logits = self._model(x[None]).logits[0].float()
                lp = torch.log_softmax(logits, dim=-1).cpu().numpy()
                skip = (start - a) // ratio
                n = int(np.ceil((end - start) / ratio))
                parts.append(_fit_frames(lp[skip:], n))
        out = np.concatenate(parts, axis=0) if parts else np.zeros((0, len(self._dictionary)), np.float32)
        return _fit_frames(out, total_frames), frame_s
