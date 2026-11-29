"""Endpoints shared by both portals."""
from fastapi import APIRouter, Depends

from app import config
from app.api.deps import ip_hash
from app.services import views

router = APIRouter(prefix="/api", tags=["general"])


@router.get("/health")
def health():
    return {"status": "ok", "ai_mode": config.AI_MODE}


@router.get("/meta")
def meta(ip: str = Depends(ip_hash)):
    """Employees, technicians, priority definitions, and the caller's remaining demo replies."""
    return views.meta(ip)
