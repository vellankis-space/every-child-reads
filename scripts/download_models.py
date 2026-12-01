"""Pre-download every model referenced by a speech profile so Demo Day needs no internet.

Usage (from backend/, on the inference machine with the `speech` extra installed):
    uv run python ../scripts/download_models.py [--profile default] [--all]

ONNX models go to backend/models/onnx (one folder per quantization); transformers models go to the
Hugging Face cache (~/.cache/huggingface). Only the files the app loads are fetched.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from app.content import get_content  # noqa: E402

# transformers loads safetensors weights + configs/tokenizers; skip pytorch_model.bin duplicates etc.
HF_WEIGHT_PATTERNS = ["*.json", "*.safetensors", "*.txt", "*.model", "*.tiktoken"]


def download(name: str, spec: dict) -> None:
    kind = spec["kind"]
    model = spec.get("model")
    if kind == "fake" or not model:
        return
    print(f"-> {name}: {kind} {model}")
    if kind in {"mms_aligner", "whisper"}:
        from huggingface_hub import snapshot_download

        snapshot_download(model, allow_patterns=HF_WEIGHT_PATTERNS)
    elif kind == "indic_multi":
        # Gated: accept the terms on the model page and `huggingface-cli login` first.
        from huggingface_hub import snapshot_download

        snapshot_download(model, revision=spec.get("revision"))
    elif kind in {"onnx_asr", "onnx_ctc_aligner"}:
        import onnx_asr
        from app.speech.onnx_asr_provider import onnx_local_dir

        path = onnx_local_dir(model, spec.get("quantization"))
        path.parent.mkdir(parents=True, exist_ok=True)
        onnx_asr.load_model(model, str(path), quantization=spec.get("quantization"), providers=["CPUExecutionProvider"])
    else:
        raise ValueError(f"unknown provider kind: {kind}")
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
        names = [*prof.aligner_names(), *prof.asr.values()]

    failed: dict[str, str] = {}
    for name in dict.fromkeys(names):
        spec = speech.providers[name]
        try:
            download(name, {"kind": spec.kind, **spec.extra()})
        except Exception as exc:  # keep going so one bad provider doesn't hide the rest
            failed[name] = f"{type(exc).__name__}: {exc}"
            print(f"   FAILED: {name}: {failed[name]}")

    if failed:
        print(f"\n{len(failed)} provider(s) failed: {', '.join(failed)}")
        sys.exit(1)
    print("All models present.")


if __name__ == "__main__":
    main()
