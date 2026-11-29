"""Pre-download every model referenced by a speech profile so Demo Day needs no internet.

Usage (from repo root, on the inference machine with the `speech` extra installed):
    cd backend && uv run python ../scripts/download_models.py [--profile default] [--all]

Models are cached under backend/models (ECR_MODELS_DIR) and the Hugging Face cache.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from app.config import get_settings  # noqa: E402
from app.content import get_content  # noqa: E402


def download(name: str, spec: dict) -> None:
    kind = spec["kind"]
    model = spec.get("model")
    if kind == "fake" or not model:
        return
    print(f"-> {name}: {kind} {model}")
    if kind == "mms_aligner":
        from huggingface_hub import snapshot_download

        snapshot_download(model)
    elif kind == "whisper":
        from huggingface_hub import snapshot_download

        snapshot_download(model, allow_patterns=["*.json", "*.safetensors", "*.txt", "*.model", "*.tiktoken"])
    elif kind == "onnx_asr":
        import onnx_asr

        safe = model.replace("/", "__")
        path = get_settings().models_dir / "onnx" / safe
        path.parent.mkdir(parents=True, exist_ok=True)
        onnx_asr.load_model(model, str(path), quantization=spec.get("quantization"), providers=["CPUExecutionProvider"])
    print("   ok")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default=os.environ.get("ECR_SPEECH_PROFILE", "default"))
    parser.add_argument("--all", action="store_true", help="download every provider in speech.yaml")
    args = parser.parse_args()

    speech = get_content().speech
    if args.all:
        names = list(speech.providers)
    else:
        prof = speech.profiles[args.profile]
        names = [prof.aligner, *prof.asr.values()]
    for name in dict.fromkeys(names):
        spec = speech.providers[name]
        download(name, {"kind": spec.kind, **spec.extra()})
    print("All models present.")


if __name__ == "__main__":
    main()
