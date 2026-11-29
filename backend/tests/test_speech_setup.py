"""Setup-path regressions: per-quantization ONNX folders, resilient warm-up, ECR_HF_OFFLINE."""

from __future__ import annotations

import os
from types import SimpleNamespace

from app.config import get_settings
from app.speech.fake import FakeSpeech
from app.speech.onnx_asr_provider import OnnxAsrTranscriber, onnx_local_dir
from app.speech.registry import SpeechRegistry


def test_onnx_local_dir_is_per_quantization():
    repo = "OpenVoiceOS/ai4bharat-indicconformer-te-onnx"
    fp32 = onnx_local_dir(repo, None)
    int8 = onnx_local_dir(repo, "int8")
    # fp32 keeps the original path so existing downloads stay valid
    assert fp32 == get_settings().models_dir / "onnx" / "OpenVoiceOS__ai4bharat-indicconformer-te-onnx"
    assert int8 != fp32
    assert int8.name.endswith("--int8")
    assert OnnxAsrTranscriber("x", repo, "te", quantization="int8")._local_dir() == int8


class _BrokenSpeech(FakeSpeech):
    def load(self) -> None:
        raise RuntimeError("model file missing")


def test_warmup_reports_failures_and_loads_the_rest():
    reg = SpeechRegistry("fake")
    # a profile whose Telugu ASR is broken but aligner and English ASR work
    reg.profile = SimpleNamespace(aligner="al", asr={"te": "bad", "en": "good"})
    reg._instances = {"al": FakeSpeech("al"), "bad": _BrokenSpeech("bad"), "good": FakeSpeech("good")}

    result = reg.warmup()

    assert result["ok"] is False
    assert set(result["errors"]) == {"bad"}
    assert "model file missing" in result["errors"]["bad"]
    providers = result["status"]["providers"]
    assert providers["al"]["loaded"] is True
    assert providers["good"]["loaded"] is True
    assert providers["bad"]["loaded"] is False
    assert "infer:good" in result["timings"]


def test_warmup_ok_with_working_providers():
    result = SpeechRegistry("fake").warmup()
    assert result["ok"] is True
    assert result["errors"] == {}


def test_ecr_hf_offline_sets_hf_hub_offline(monkeypatch):
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    monkeypatch.setenv("ECR_HF_OFFLINE", "true")
    get_settings.cache_clear()
    try:
        get_settings()
        assert os.environ.get("HF_HUB_OFFLINE") == "1"
    finally:
        monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
        get_settings.cache_clear()
