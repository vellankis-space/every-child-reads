"""CTC aligners: one acoustic pass per recording, then alignment / scoring on the matrix.

``CtcAlignerBase.analyse()`` runs the model once and returns ``CtcEmissions``. The scorer then
asks it, without touching the model again, to

* align the words the child actually said (the ASR transcript) to get honest timings,
* align a short run of reference words inside a gap the ASR left empty,
* score a reference word inside a span (goodness of pronunciation), or
* rank closed-set candidates for one span (spoken letters).

Concrete models: ``OnnxCtcAligner`` (NeMo CTC via onnx-asr: IndicConformer for Telugu in its
own script, Parakeet-CTC for English) and ``MMSAligner`` (wav2vec2 MMS over uroman letters).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import ctc
from .base import SAMPLE_RATE, AlignmentError, ProviderInfo, WordSpan

log = logging.getLogger(__name__)


@dataclass
class CtcEmissions:
    logp: np.ndarray  # [frames, vocab] log-probabilities
    frame_s: float
    blank: int
    encoder: object  # the aligner (for ``encode``)
    star_logprob: float = -3.0
    pad_s: float = 0.12
    cache: dict = field(default_factory=dict)

    @property
    def duration(self) -> float:
        return self.logp.shape[0] * self.frame_s

    def encode(self, word: str, lang: str) -> list[int]:
        key = (word, lang)
        if key not in self.cache:
            self.cache[key] = self.encoder.encode(word, lang)  # type: ignore[attr-defined]
        return self.cache[key]

    def spellings(self, word: str, lang: str) -> list[list[int]]:
        key = ("*", word, lang)
        if key not in self.cache:
            fn = getattr(self.encoder, "encode_all", None)
            self.cache[key] = fn(word, lang) if fn else [t for t in [self.encode(word, lang)] if t]
        return self.cache[key]

    def _frames(self, start_s: float | None, end_s: float | None) -> tuple[int, int]:
        T = self.logp.shape[0]
        f0 = 0 if start_s is None else max(0, int(np.floor(start_s / self.frame_s)))
        f1 = T if end_s is None else min(T, int(np.ceil(end_s / self.frame_s)))
        return f0, max(f0, f1)

    def align(
        self,
        words: list[str],
        lang: str,
        start_s: float | None = None,
        end_s: float | None = None,
        *,
        star_between: bool = True,
    ) -> list[WordSpan | None]:
        """Align ``words`` in order inside [start_s, end_s). ``None`` for unspellable words.

        Raises ``AlignmentError`` if the window is too short for the text."""
        f0, f1 = self._frames(start_s, end_s)
        units = [ctc.WordUnits(self.encode(w, lang)) for w in words]
        try:
            spans = ctc.forced_align(
                self.logp[f0:f1],
                units,
                self.blank,
                star_between=star_between,
                star_logprob=self.star_logprob,
                pad_frames=max(1, round(self.pad_s / self.frame_s)),
            )
        except ValueError as exc:
            raise AlignmentError(str(exc)) from exc
        out: list[WordSpan | None] = []
        for i, (w, sp) in enumerate(zip(words, spans, strict=True)):
            if sp is None:
                out.append(None)
                continue
            g = ctc.best_gop(self.logp[f0 + sp.core_start : f0 + sp.core_end], self.spellings(w, lang), self.blank)
            out.append(
                WordSpan(
                    i,
                    w,
                    round((f0 + sp.start) * self.frame_s, 3),
                    round((f0 + sp.end) * self.frame_s, 3),
                    round(g, 4),
                )
            )
        return out

    def gop(self, word: str, lang: str, start_s: float, end_s: float) -> float | None:
        """Goodness of pronunciation of ``word`` over [start_s, end_s); ``None`` if unspellable."""
        spell = self.spellings(word, lang)
        if not spell:
            return None
        f0, f1 = self._frames(start_s, end_s)
        shortest = min(len(t) for t in spell)
        if f1 - f0 < shortest:  # widen a too-short span symmetrically
            need = shortest - (f1 - f0) + 2
            f0, f1 = max(0, f0 - need // 2 - 1), min(self.logp.shape[0], f1 + need // 2 + 1)
        return round(ctc.best_gop(self.logp[f0:f1], spell, self.blank), 4)

    def decode_candidates(
        self, candidates: list[str], lang: str, switch_logprob: float = -2.0
    ) -> list[tuple[int, float, float]]:
        """Closed-set continuous recognition over the whole recording (spoken letters)."""
        toks = [(self.spellings(c, lang) or [[]])[0] for c in candidates]
        segs = ctc.decode_loop(
            self.logp, toks, self.blank, switch_logprob=switch_logprob, garbage_logprob=self.star_logprob
        )
        return [(ci, round(f0 * self.frame_s, 3), round(f1 * self.frame_s, 3)) for ci, f0, f1 in segs]

    def candidate_posteriors(self, candidates: list[str], lang: str, start_s: float, end_s: float) -> list[float]:
        """Posterior over closed-set candidate texts for one span (softmax of forced log-liks)."""
        f0, f1 = self._frames(start_s, end_s)
        seg = self.logp[f0:f1]
        return ctc.softmax([ctc.best_loglik(seg, self.spellings(c, lang), self.blank) for c in candidates])


class CtcAlignerBase:
    """Shared ``Aligner`` behaviour on top of a CTC model."""

    kind = "ctc_aligner"
    name: str
    model_id: str
    device: str = "cpu"
    blank_id: int = 0

    def __init__(self, star_logprob: float = -3.0, pad_s: float = 0.12):
        self.star_logprob = float(star_logprob)
        self.pad_s = float(pad_s)

    # -- to implement --------------------------------------------------------------------------
    def load(self) -> None:  # pragma: no cover - model specific
        raise NotImplementedError

    def log_probs(self, audio: np.ndarray) -> tuple[np.ndarray, float]:  # pragma: no cover
        """[frames, vocab] log-probabilities for 16 kHz mono audio, and the frame length (s)."""
        raise NotImplementedError

    def encode(self, word: str, lang: str) -> list[int]:  # pragma: no cover
        raise NotImplementedError

    @property
    def loaded(self) -> bool:  # pragma: no cover
        raise NotImplementedError

    # -- shared --------------------------------------------------------------------------------
    def info(self) -> ProviderInfo:
        return ProviderInfo(
            self.name,
            self.kind,
            self.model_id,
            self.device,
            self.loaded,
            extra={"star_logprob": self.star_logprob, "pad_s": self.pad_s},
        )

    def analyse(self, audio: np.ndarray, sr: int) -> CtcEmissions:
        self.load()
        if sr != SAMPLE_RATE:
            from .audio import resample

            audio = resample(audio, sr, SAMPLE_RATE)
        logp, frame_s = self.log_probs(np.ascontiguousarray(audio, dtype=np.float32))
        return CtcEmissions(logp.astype(np.float32), frame_s, self.blank_id, self, self.star_logprob, self.pad_s)

    def align(self, audio: np.ndarray, sr: int, tokens: list[str], lang: str) -> list[WordSpan]:
        """Whole-passage alignment (aligner-only mode). Scores are GOP in [0, 1]."""
        if not tokens:
            return []
        em = self.analyse(audio, sr)
        spans = em.align(tokens, lang)
        if all(s is None for s in spans):
            raise AlignmentError("no alignable characters in reference")
        return [s if s is not None else WordSpan(i, tokens[i], None, None, 0.0) for i, s in enumerate(spans)]


def _fit_frames(lp: np.ndarray, n: int) -> np.ndarray:
    """Trim or edge-pad ``lp`` to exactly ``n`` frames (chunk outputs are off by one frame)."""
    if lp.shape[0] >= n:
        return lp[:n]
    pad = np.repeat(lp[-1:], n - lp.shape[0], axis=0) if lp.shape[0] else np.zeros((n, lp.shape[1]), lp.dtype)
    return np.concatenate([lp, pad], axis=0)


class OnnxCtcAligner(CtcAlignerBase):
    """NeMo Conformer-CTC models through onnx-asr (IndicConformer, Parakeet-CTC)."""

    kind = "onnx_ctc_aligner"

    def __init__(
        self,
        name: str,
        model: str,
        quantization: str | None = None,
        max_chunk_seconds: float = 25.0,
        lowercase: bool = False,
        star_logprob: float = -3.0,
        pad_s: float = 0.12,
        **_: object,
    ):
        super().__init__(star_logprob, pad_s)
        self.name = name
        self.model_id = model
        self.quantization = quantization
        self.max_chunk_seconds = max_chunk_seconds
        self.lowercase = lowercase
        self._adapter = None
        self._pieces: dict[str, int] = {}

    @property
    def loaded(self) -> bool:
        return self._adapter is not None

    def load(self) -> None:
        if self._adapter is not None:
            return
        import onnx_asr

        from .device import onnx_providers
        from .onnx_asr_provider import onnx_local_dir

        providers = onnx_providers()
        path: Path = onnx_local_dir(self.model_id, self.quantization)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._adapter = onnx_asr.load_model(
            self.model_id, str(path), quantization=self.quantization, providers=providers
        )
        asr = self._adapter.asr
        if not hasattr(asr, "_encode") or not hasattr(asr, "_vocab"):
            raise RuntimeError(f"{self.model_id} is not a CTC model onnx-asr can expose")
        self.device = ",".join(providers)
        vocab: dict[int, str] = asr._vocab
        self.blank_id = int(getattr(asr, "_blank_idx", len(vocab) - 1))
        # onnx-asr turns the SentencePiece word marker into a leading space
        self._pieces = {tok: i for i, tok in vocab.items() if i != self.blank_id and not tok.startswith("<")}
        self._frame_s = float(asr.window_step * asr._subsampling_factor)
        log.info(
            "CTC aligner %s loaded (%d pieces, %.0f ms frames)", self.model_id, len(self._pieces), self._frame_s * 1000
        )

    def encode(self, word: str, lang: str) -> list[int]:
        self.load()
        w = word.lower() if self.lowercase else word
        return ctc.encode_pieces(w, self._pieces, word_start=" ")

    def encode_all(self, word: str, lang: str) -> list[list[int]]:
        self.load()
        w = word.lower() if self.lowercase else word
        return ctc.encode_all(w, self._pieces, word_start=" ")

    def log_probs(self, audio: np.ndarray) -> tuple[np.ndarray, float]:
        from .audio import AudioClip, chunk_boundaries

        assert self._adapter is not None
        asr = self._adapter.asr
        fs = self._frame_s
        hop = int(round(fs * SAMPLE_RATE))
        clip = AudioClip(audio, SAMPLE_RATE)
        parts: list[np.ndarray] = []
        for start, end in chunk_boundaries(clip, self.max_chunk_seconds):
            # snap chunk edges to the frame grid so concatenated frames stay on one time base
            a = int(round(start * SAMPLE_RATE / hop)) * hop
            b = min(len(audio), int(round(end * SAMPLE_RATE / hop)) * hop) if end < clip.duration else len(audio)
            if b <= a:
                continue
            seg = audio[a:b]
            n_frames = int(np.ceil(len(seg) / hop))
            if len(seg) < hop * 2:  # too short for the model; treat as silence
                lp = np.full((n_frames, len(asr._vocab)), -20.0, dtype=np.float32)
                lp[:, self.blank_id] = 0.0
            else:
                feats, lens = asr._preprocessor(seg[None, :], np.array([len(seg)], dtype=np.int64))
                out, out_lens = asr._encode(feats, lens)
                lp = out[0, : int(out_lens[0])]
            parts.append(_fit_frames(lp, n_frames))
        if not parts:
            raise AlignmentError("empty audio")
        return np.concatenate(parts, axis=0), fs
