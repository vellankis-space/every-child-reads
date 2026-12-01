"""Provider registry: builds aligner / transcribers from ``content/speech.yaml`` + settings.

A single global inference lock serialises model calls (MPS and onnxruntime sessions are
not meant to be hit concurrently, and the demo machine runs one job at a time anyway).
"""

from __future__ import annotations

import logging
import threading
import time
from functools import lru_cache
from typing import Any

import numpy as np

from ..config import get_settings
from ..content import get_content
from ..content.loader import SpeechProviderDef
from .base import SAMPLE_RATE, Aligner, Transcriber
from .fake import FakeSpeech

log = logging.getLogger(__name__)

inference_lock = threading.Lock()


def build_provider(name: str, spec: SpeechProviderDef) -> Any:
    kind = spec.kind
    kwargs = spec.extra()
    if kind == "fake":
        return FakeSpeech(name)
    if kind == "mms_aligner":
        from .mms_aligner import MMSAligner

        return MMSAligner(name=name, **kwargs)
    if kind == "onnx_ctc_aligner":
        from .ctc_aligner import OnnxCtcAligner

        return OnnxCtcAligner(name=name, **kwargs)
    if kind == "indic_multi":
        from .indic_multi_provider import IndicMultiTranscriber

        return IndicMultiTranscriber(name=name, **kwargs)
    if kind == "onnx_asr":
        from .onnx_asr_provider import OnnxAsrTranscriber

        return OnnxAsrTranscriber(name=name, **kwargs)
    if kind == "whisper":
        from .whisper_provider import WhisperTranscriber

        return WhisperTranscriber(name=name, **kwargs)
    raise ValueError(f"unknown speech provider kind: {kind}")


def _aligner_names(profile: Any) -> list[str]:
    al = profile.aligner
    return [al] if isinstance(al, str) else list(dict.fromkeys(al.values()))


def _aligner_for(profile: Any, lang: str) -> str:
    al = profile.aligner
    if isinstance(al, str):
        return al
    return al.get(lang) or next(iter(al.values()))


class SpeechRegistry:
    def __init__(self, profile: str | None = None):
        settings = get_settings()
        self.config = get_content().speech
        self.profile_name = profile or settings.speech_profile
        if self.profile_name not in self.config.profiles:
            raise ValueError(f"speech profile '{self.profile_name}' not in speech.yaml")
        self.profile = self.config.profiles[self.profile_name]
        self.asr_enabled = settings.asr_enabled
        self._instances: dict[str, Any] = {}
        self._lock = threading.Lock()

    # -- construction ------------------------------------------------------------------------
    def _get(self, name: str) -> Any:
        with self._lock:
            if name not in self._instances:
                spec = self.config.providers.get(name)
                if spec is None:
                    raise ValueError(f"speech provider '{name}' not defined")
                self._instances[name] = build_provider(name, spec)
            return self._instances[name]

    def aligner(self, lang: str = "te") -> Aligner:
        return self._get(_aligner_for(self.profile, lang))

    def transcriber(self, lang: str) -> Transcriber | None:
        if not self.asr_enabled:
            return None
        name = self.profile.asr.get(lang)
        return self._get(name) if name else None

    # -- introspection -----------------------------------------------------------------------
    def provenance(self, lang: str) -> dict:
        al = self.aligner(lang).info()
        tr = self.transcriber(lang)
        return {
            "profile": self.profile_name,
            "aligner": {"name": al.name, "model": al.model, "device": al.device},
            "asr": ({"name": tr.info().name, "model": tr.info().model, "device": tr.info().device} if tr else None),
            "asr_enabled": self.asr_enabled,
        }

    def status(self) -> dict:
        providers = {}
        for name in {*_aligner_names(self.profile), *self.profile.asr.values()}:
            inst = self._instances.get(name)
            if inst is None:
                spec = self.config.providers[name]
                providers[name] = {
                    "name": name,
                    "kind": spec.kind,
                    "model": spec.extra().get("model", spec.kind),
                    "loaded": False,
                    "device": "",
                }
            else:
                providers[name] = inst.info().to_json()
        return {
            "profile": self.profile_name,
            "profiles": list(self.config.profiles),
            "asr_enabled": self.asr_enabled,
            "aligner": self.profile.aligner,  # name, or {lang: name}
            "asr": dict(self.profile.asr),
            "providers": providers,
        }

    def warmup(self) -> dict:
        """Load every provider in the profile and run a one-second silent clip through each ASR.

        Each provider is tried independently: one that fails is reported in ``errors`` and the
        others still load, so the caller sees exactly what is broken instead of a bare 500.
        """
        timings: dict[str, float] = {}
        errors: dict[str, str] = {}
        silence = np.zeros(SAMPLE_RATE, dtype=np.float32)

        def attempt(label: str, name: str, fn) -> bool:
            t0 = time.perf_counter()
            try:
                fn()
            except Exception as exc:
                log.exception("warmup %s failed for %s", label, name)
                errors[name] = f"{label}: {type(exc).__name__}: {exc}"[:200]
                return False
            finally:
                timings[f"{label}:{name}"] = round(time.perf_counter() - t0, 2)
            return True

        with inference_lock:
            for al_name in _aligner_names(self.profile):
                try:
                    al = self._get(al_name)
                except Exception as exc:
                    log.exception("warmup could not build aligner %s", al_name)
                    errors[al_name] = f"build: {type(exc).__name__}: {exc}"[:200]
                else:
                    attempt("load", al.name, al.load)
            for lang in ("te", "en"):
                try:
                    tr = self.transcriber(lang)
                except Exception as exc:
                    name = self.profile.asr.get(lang, lang)
                    log.exception("warmup could not build transcriber %s", name)
                    errors[name] = f"build: {type(exc).__name__}: {exc}"[:200]
                    continue
                if tr is None or tr.name in errors:
                    continue
                if attempt("load", tr.name, tr.load):
                    attempt("infer", tr.name, lambda tr=tr, lang=lang: tr.transcribe(silence, SAMPLE_RATE, lang))
        if errors:
            log.warning("speech warmup finished with errors: %s", errors)
        else:
            log.info("speech warmup ok: %s", timings)
        return {"ok": not errors, "timings": timings, "errors": errors, "status": self.status()}


@lru_cache
def get_registry() -> SpeechRegistry:
    return SpeechRegistry()


def reset_registry() -> None:
    get_registry.cache_clear()
