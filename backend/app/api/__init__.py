from fastapi import APIRouter

from . import assessments, auth, cycles, dashboard, orgs, passages, speech

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router)
api_router.include_router(orgs.router)
api_router.include_router(cycles.router)
api_router.include_router(passages.router)
api_router.include_router(assessments.router)
api_router.include_router(dashboard.router)
api_router.include_router(speech.router)

__all__ = ["api_router"]
