"""Hardware selection: cuda > mps > cpu for torch; CUDA > CoreML > CPU for onnxruntime."""

from __future__ import annotations

from ..config import get_settings


def torch_device() -> str:
    override = get_settings().torch_device
    if override:
        return override
    try:
        import torch
    except Exception:
        return "cpu"
    if torch.cuda.is_available():
        return "cuda"
    mps = getattr(torch.backends, "mps", None)
    if mps is not None and mps.is_available():
        return "mps"
    return "cpu"


def onnx_providers() -> list[str]:
    override = get_settings().onnx_providers
    if override:
        return [p.strip() for p in override.split(",") if p.strip()]
    try:
        import onnxruntime as ort

        available = set(ort.get_available_providers())
    except Exception:
        return ["CPUExecutionProvider"]
    preferred = ["CUDAExecutionProvider", "CoreMLExecutionProvider", "CPUExecutionProvider"]
    chosen = [p for p in preferred if p in available]
    return chosen or ["CPUExecutionProvider"]
