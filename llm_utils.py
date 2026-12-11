"""Thin wrapper around Groq's OpenAI-compatible /chat/completions endpoint."""
import re
import time

import httpx

from config import BASE_URL, TIMEOUT, get_api_key, reasoning_params


class LLMError(RuntimeError):
    """A readable error for anything that goes wrong talking to Groq."""


_MODE = {}             # model -> "object" once we learn it does not support json_schema
_NO_REASONING = set()  # models that rejected the reasoning_effort setting


def strip_think(text):
    return re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL).strip()


def _secs(value):
    """Parse Groq time strings like '7.66s', '2m59.56s', '250ms' or plain '2' into seconds."""
    if not value:
        return 0.0
    parts = re.findall(r"(\d+(?:\.\d+)?)(ms|h|m|s)", value)
    if not parts:
        try:
            return float(value)
        except ValueError:
            return 0.0
    mult = {"ms": 0.001, "s": 1, "m": 60, "h": 3600}
    return sum(float(n) * mult[u] for n, u in parts)


def _post(payload, headers, attempts=5):
    for attempt in range(attempts):
        try:
            r = httpx.post(f"{BASE_URL}/chat/completions", json=payload, headers=headers, timeout=TIMEOUT)
        except httpx.ConnectError:
            raise LLMError("Cannot reach Groq. Check your internet connection.")
        except httpx.TimeoutException:
            raise LLMError("Groq took too long to answer. Try again in a moment.")
        if r.status_code == 429:
            wait = _secs(r.headers.get("retry-after", "5")) + 0.5
            if wait > 90:   # a daily limit, not worth sleeping on
                raise LLMError(f"Groq free-tier daily limit reached. Try again in about {wait/60:.0f} minutes "
                               "(or use a different model, which has its own limit).")
            if attempt < attempts - 1:
                time.sleep(wait)   # per-minute limit: wait as Groq asks, then retry
                continue
        return r
    return r


def groq_chat(messages, model, schema=None, temperature=0.0, max_tokens=2048):
    key = get_api_key()
    if not key:
        raise LLMError("No Groq API key found. Put GROQ_API_KEY in the .env file or paste it into the sidebar.")
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    payload = {"model": model, "messages": messages, "temperature": temperature,
               "max_completion_tokens": max_tokens}
    if model not in _NO_REASONING:
        payload.update(reasoning_params(model))
    if schema is not None:
        if _MODE.get(model) == "object":
            payload["response_format"] = {"type": "json_object"}
        else:
            payload["response_format"] = {"type": "json_schema",
                                          "json_schema": {"name": "extraction", "strict": True, "schema": schema}}

    r = _post(payload, headers)
    for _ in range(3):   # automatic fixes for models that do not accept a setting
        if r.status_code != 400:
            break
        msg = r.text.lower()
        rf = payload.get("response_format", {})
        if "reasoning" in msg and "reasoning_effort" in payload:
            payload.pop("reasoning_effort", None)
            _NO_REASONING.add(model)
        elif rf.get("type") == "json_schema" and ("not support" in msg or "response format" in msg or "strict" in msg):
            _MODE[model] = "object"
            payload["response_format"] = {"type": "json_object"}
        else:
            break
        r = _post(payload, headers)

    if r.status_code == 401:
        raise LLMError("Groq rejected your API key (401). Create a new one at console.groq.com/keys.")
    if r.status_code in (403, 404):
        raise LLMError(f"Model '{model}' was not found or your account cannot use it ({r.status_code}). "
                       "Check the model name in the sidebar.")
    if r.status_code == 413:
        raise LLMError("The document is too large for the free tier's per-minute token limit. "
                       "Lower MAX_PDF_CHARS in .env.")
    if r.status_code == 429:
        raise LLMError("Groq rate limit still exceeded after retries. Wait a minute and try again.")
    if r.status_code >= 500:
        raise LLMError(f"Groq service error ({r.status_code}). Try again shortly.")
    if r.status_code >= 400:
        raise LLMError(f"Groq error {r.status_code}: {r.text[:300]}")

    # Be polite to the free tier: if few tokens are left this minute, wait for the window to reset.
    try:
        left = float(r.headers.get("x-ratelimit-remaining-tokens", "99999"))
        if left < 3000:
            time.sleep(min(_secs(r.headers.get("x-ratelimit-reset-tokens", "")) + 0.3, 20))
    except ValueError:
        pass

    content = (r.json().get("choices") or [{}])[0].get("message", {}).get("content") or ""
    return strip_think(content)
