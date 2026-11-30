"""One-off check that the OpenAI API key, model, and billing work.

Run:  python scripts/check_openai.py   (costs a fraction of a cent)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so `app` imports from the project root

from openai import OpenAI

from app import config

if not config.KEY_CONFIGURED:
    raise SystemExit("No real OPENAI_API_KEY / OPENAI_MODEL in .env, so the app will use mock mode.")

# The client sends the key in an HTTP "Authorization: Bearer ..." header.
client = OpenAI(api_key=config.OPENAI_API_KEY, timeout=config.OPENAI_TIMEOUT_SECONDS)

response = client.responses.create(
    model=config.OPENAI_MODEL,
    input="In one sentence, what does a DNS server do?",
)

print("Reply:", response.output_text)
print("Usage:", response.usage)
