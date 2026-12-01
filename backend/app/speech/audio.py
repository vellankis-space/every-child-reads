"""WAV decoding, resampling, chunking and simple level measurements (numpy only)."""

from __future__ import annotations

import io
import math
from dataclasses import dataclass

import numpy as np
import soundfile as sf

from .base import SAMPLE_RATE


@dataclass
class AudioClip:
    samples: np.ndarray  # float32 mono in [-1, 1]
    sr: int

    @property
    def duration(self) -> float:
        return len(self.samples) / self.sr

    def slice(self, start_s: float, end_s: float, pad_s: float = 0.0) -> AudioClip:
        a = max(0, int((start_s - pad_s) * self.sr))
        b = min(len(self.samples), int((end_s + pad_s) * self.sr))
        return AudioClip(self.samples[a:b].copy(), self.sr)

    def rms(self) -> float:
        if len(self.samples) == 0:
            return 0.0
        return float(np.sqrt(np.mean(np.square(self.samples, dtype=np.float64))))

    def to_wav_bytes(self) -> bytes:
        buf = io.BytesIO()
        sf.write(buf, self.samples, self.sr, format="WAV", subtype="PCM_16")
        return buf.getvalue()


def resample_linear(samples: np.ndarray, sr: int, target: int) -> np.ndarray:
    if sr == target or len(samples) == 0:
        return samples.astype(np.float32, copy=False)
    n_out = int(round(len(samples) * target / sr))
    x_old = np.linspace(0.0, 1.0, num=len(samples), endpoint=False)
    x_new = np.linspace(0.0, 1.0, num=n_out, endpoint=False)
    return np.interp(x_new, x_old, samples).astype(np.float32)


def resample(samples: np.ndarray, sr: int, target: int = SAMPLE_RATE) -> np.ndarray:
    """Resample with torchaudio when available (better quality), else linear interpolation."""
    if sr == target:
        return samples.astype(np.float32, copy=False)
    try:  # pragma: no cover - exercised only with the speech extra installed
        import torch
        import torchaudio.functional as taf

        t = torch.from_numpy(np.ascontiguousarray(samples, dtype=np.float32))
        return taf.resample(t, sr, target).numpy()
    except Exception:
        return resample_linear(samples, sr, target)


def load_wav(data: bytes | str, target_sr: int = SAMPLE_RATE) -> AudioClip:
    """Decode WAV/FLAC/OGG bytes or a path into float32 mono at ``target_sr``."""
    src = io.BytesIO(data) if isinstance(data, bytes | bytearray) else data
    samples, sr = sf.read(src, dtype="float32", always_2d=True)
    mono = samples.mean(axis=1) if samples.shape[1] > 1 else samples[:, 0]
    mono = np.clip(mono, -1.0, 1.0)
    return AudioClip(resample(mono, sr, target_sr), target_sr)


def chunk_boundaries(
    clip: AudioClip, max_seconds: float, search_seconds: float = 2.0, frame_ms: int = 20
) -> list[tuple[float, float]]:
    """Split points for long audio into chunks of at most ``max_seconds``.

    Chunks are balanced (equal targets) rather than greedy, so the last one is never a short
    stub with too little context for the recogniser; each cut is moved to the quietest frame
    within ``search_seconds`` before its target."""
    dur = clip.duration
    if dur <= max_seconds:
        return [(0.0, dur)]
    n = math.ceil(dur / max_seconds)
    target_len = dur / n
    frame = int(clip.sr * frame_ms / 1000)
    n_frames = max(1, len(clip.samples) // frame)
    energy = np.array([float(np.mean(np.square(clip.samples[i * frame : (i + 1) * frame]))) for i in range(n_frames)])
    bounds: list[tuple[float, float]] = []
    start = 0.0
    for k in range(1, n):
        target = min(start + max_seconds, k * target_len + search_seconds / 2)
        lo = int(max(start + 1.0, target - search_seconds) * clip.sr / frame)
        hi = int(min(dur - 0.5, target) * clip.sr / frame)
        cut_frame = lo + int(np.argmin(energy[lo:hi])) if hi > lo else int(target * clip.sr / frame)
        cut = cut_frame * frame / clip.sr
        bounds.append((start, cut))
        start = cut
    bounds.append((start, dur))
    return bounds


def seconds_to_frames(seconds: float, stride_ms: float) -> int:
    return int(math.floor(seconds * 1000 / stride_ms))
