"""Central configuration. All settings come from environment variables (.env)."""
import os
from dotenv import load_dotenv

# Reads .env and loads its values as environment variables.
load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "")
# "live" calls OpenAI; "mock" returns clearly labeled simulated responses.
AI_MODE = os.getenv("AI_MODE", "live").lower()
OPENAI_TIMEOUT_SECONDS = float(os.getenv("OPENAI_TIMEOUT_SECONDS", "30"))
DATABASE_PATH = os.getenv("DATABASE_PATH", "middleman.db")

# A missing key must not crash startup: mock mode and human escalation still work.
PLACEHOLDERS = {"", "your_api_key_here", "your_selected_model"}
AI_AVAILABLE = AI_MODE == "mock" or (
    OPENAI_API_KEY not in PLACEHOLDERS and OPENAI_MODEL not in PLACEHOLDERS
)