"""MiddleMan - TicketAI: FastAPI application."""
from fastapi import FastAPI
import config

app = FastAPI(
    title="MiddleMan - TicketAI",
    description="Multi-agent AI IT support and ticket management platform",
)


@app.get("/api/health")
def health():
    # Reports configuration state without ever exposing the key itself.
    return {
        "status": "ok",
        "ai_mode": config.AI_MODE,
        "ai_available": config.AI_AVAILABLE,
    }
