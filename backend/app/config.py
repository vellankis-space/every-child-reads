"""Application settings (environment variables prefixed with ``ECR_``)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ECR_", env_file=BACKEND_DIR / ".env", extra="ignore")

    app_name: str = "Every Child Reads"
    env: str = "dev"
    # Signing key for session cookies. Override in production.
    secret_key: str = "ecr-dev-secret-change-me"
    # Single shared PIN shown to the panel; gates the persona switcher on a public tunnel URL.
    demo_pin: str = "2026"
    session_max_age_seconds: int = 12 * 3600
    cookie_secure: bool = False

    database_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'ecr.db').as_posix()}"
    data_dir: Path = BACKEND_DIR / "data"
    audio_dir: Path = BACKEND_DIR / "data" / "audio"
    models_dir: Path = BACKEND_DIR / "models"
    content_dir: Path = REPO_DIR / "content"
    fonts_dir: Path = BACKEND_DIR / "fonts"
    frontend_dist: Path = REPO_DIR / "frontend" / "dist"

    # Audio handling
    audio_retention_days: int = 7
    max_audio_seconds: int = 75
    min_audio_seconds: float = 1.0
    silence_rms_threshold: float = 0.004

    # Speech pipeline
    asr_enabled: bool = True
    speech_profile: str = "default"
    # Optional hardware overrides, e.g. ECR_TORCH_DEVICE=cpu, ECR_ONNX_PROVIDERS=CPUExecutionProvider
    torch_device: str | None = None
    onnx_providers: str | None = None
    hf_offline: bool = False
    job_concurrency: int = 1
    warmup_on_startup: bool = False

    # Fixed demo persona list is seeded; this toggles the "DEMO DATA" banner in API responses.
    demo_mode: bool = True

    @field_validator("data_dir", "audio_dir", "models_dir", "content_dir", "fonts_dir", "frontend_dist")
    @classmethod
    def _absolute(cls, value: Path) -> Path:
        value = Path(value)
        return value if value.is_absolute() else (BACKEND_DIR / value).resolve()

    @property
    def speech_config_path(self) -> Path:
        return self.content_dir / "speech.yaml"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.hf_offline:
        # Read by huggingface_hub at import; every model import is lazy, i.e. after this point.
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.audio_dir.mkdir(parents=True, exist_ok=True)
    return settings
