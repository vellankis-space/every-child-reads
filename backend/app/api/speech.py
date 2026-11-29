"""Speech model status / warm-up and health."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter

from .. import __version__
from ..config import get_settings
from ..deps import UserDep
from ..jobs import get_queue
from ..speech.registry import get_registry

router = APIRouter(tags=["speech"])


@router.get("/health")
def health() -> dict:
    s = get_settings()
    return {"ok": True, "version": __version__, "env": s.env, "profile": s.speech_profile}


@router.get("/speech/status")
def speech_status(_: UserDep) -> dict:
    q = get_queue()
    return {**get_registry().status(), "queue": {"pending": q.pending, "in_flight": sorted(q.in_flight)}}


@router.post("/speech/warmup")
async def speech_warmup(_: UserDep) -> dict:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, get_registry().warmup)


@router.get("/privacy")
def privacy(_: UserDep) -> dict:
    s = get_settings()
    reg = get_registry().status()
    return {
        "on_device": True,
        "hosted_services": [],
        "audio_retention_days": s.audio_retention_days,
        "research_consent_retains_audio": True,
        "models": reg["providers"],
        "profile": reg["profile"],
        "statement": {
            "te": "ఆడియో మరియు పిల్లల వివరాలు ఈ పరికరాన్ని వదిలి వెళ్ళవు. అన్ని మోడళ్ళు స్థానికంగా నడుస్తాయి.",
            "en": "Audio and child data never leave this device. All models run locally.",
        },
    }
