"""Settings for the Groq cloud API (free tier, needs an API key and internet)."""
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True, encoding="utf-8-sig")


def _int(name, default):
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return int(default)


BASE_URL = (os.getenv("GROQ_BASE_URL") or "https://api.groq.com/openai/v1").strip().rstrip("/")
DEFAULT_MODEL = (os.getenv("GROQ_MODEL") or "qwen/qwen3.8-27b").strip()
MAX_PDF_CHARS = _int("MAX_PDF_CHARS", 10000)
TIMEOUT = float(os.getenv("GROQ_TIMEOUT", "60"))


def get_api_key():
    """Read at call time so a key typed into the app's sidebar is picked up."""
    return (os.getenv("GROQ_API_KEY") or "").strip().strip('"').strip("'")


def reasoning_params(model):
    """Reasoning models think before answering (slow, uses tokens). Turn that down for extraction."""
    setting = (os.getenv("GROQ_REASONING_EFFORT") or "auto").strip().lower()
    if setting in ("off", "none-sent", ""):
        return {}
    if setting != "auto":
        return {"reasoning_effort": setting}
    if model.startswith("openai/gpt-oss"):
        return {"reasoning_effort": "low"}
    if model.startswith("qwen/"):
        return {"reasoning_effort": "none"}      # Qwen "instruct mode": fast, no thinking
    return {}


def groq_status(model):
    """Return (ok, message): is the key valid and is the model available to this account?"""
    key = get_api_key()
    if not key:
        return False, "No API key yet. Paste it below or put GROQ_API_KEY in the .env file."
    try:
        r = httpx.get(f"{BASE_URL}/models", headers={"Authorization": f"Bearer {key}"}, timeout=10)
    except Exception:
        return False, "Cannot reach Groq. Check your internet connection."
    if r.status_code == 401:
        return False, "Groq rejected this API key (401). Create a new key at console.groq.com/keys."
    if r.status_code != 200:
        return False, f"Groq returned status {r.status_code} while checking the key."
    ids = sorted(m.get("id", "") for m in r.json().get("data", []))
    if model.strip() in ids:
        return True, f"Key works and model '{model.strip()}' is available."
    chat = [i for i in ids if not any(w in i for w in ("whisper", "orpheus", "guard", "tts"))]
    return False, (f"Key works, but model '{model.strip()}' is not available to your account. "
                   f"Try one of: {', '.join(chat[:8])}")
