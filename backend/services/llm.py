"""Backend-only model settings and hosted inference."""
import json
import os
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "evals" / "run_2"
LOCAL = "llama3.2:latest"
MODELS = {
    "gemma_4_26b": ("cloudflare", "@cf/google/gemma-4-26b-a4b-it"),
    "gpt_oss_20b": ("cloudflare", "@cf/openai/gpt-oss-20b"),
    "gpt_oss_120b": ("groq", "openai/gpt-oss-120b"),
    "glm_4_7_flash": ("cloudflare", "@cf/zai-org/glm-4.7-flash"),
}
# Published USD per million input/output tokens.
RATES = {"gemma_4_26b": (.10, .30), "gpt_oss_20b": (.20, .30),
         "gpt_oss_120b": (.33, .71), "glm_4_7_flash": (.0605, .40)}
_wait_path = ContextVar("wait_path", default=None)
_events = ContextVar("events", default=None)


class ProviderError(RuntimeError):
    """Sanitized failure safe for reports and clients."""


# Read settings without exporting credentials.
def setting(key, default=""):
    return (os.getenv(key) or dotenv_values(ROOT / "backend" / ".env").get(key) or default).strip()


# Resolve explicit overrides before published winners.
def selected(key, default):
    path = RUN / "selection.json"
    current = json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
    return setting(key, current.get(key, default))


# Bind credentials to fixed provider endpoints.
def connection(provider):
    if provider == "groq":
        token = setting("GROQ_API_KEY")
        if not token:
            raise ProviderError("Set GROQ_API_KEY in backend/.env.")
        return "https://api.groq.com/openai", token
    account = setting("CLOUDFLARE_ACCOUNT_ID")
    token = setting("CLOUDFLARE_API_TOKEN")
    if not token or not account:
        raise ProviderError("Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN in backend/.env.")
    if not account.isalnum():
        raise ProviderError("Invalid Cloudflare account ID.")
    return f"https://api.cloudflare.com/client/v4/accounts/{account}/ai", token


# Collect usage without retaining request contents.
def record(**event):
    if _events.get() is not None:
        _events.get().append(event)


# Isolate telemetry for a single case.
@contextmanager
def measure():
    events = []
    token = _events.set(events)
    try:
        yield events
    finally:
        _events.reset(token)


# Persist provider cooldowns across benchmark restarts.
@contextmanager
def benchmark_waits(path):
    token = _wait_path.set(path)
    try:
        yield
    finally:
        _wait_path.reset(token)


# Respect server backoff and daily resets.
def retry_delay(response, provider, attempt):
    raw = response.headers.get("retry-after", "") if response is not None else ""
    if raw:
        try:
            return max(1, float(raw))
        except ValueError:
            try:
                return max(1, parsedate_to_datetime(raw).timestamp() - time.time())
            except (TypeError, ValueError, OverflowError):
                pass
    if response is not None and response.status_code == 429:
        message = response.text.lower()
        if provider == "cloudflare" and ("daily" in message or "neuron" in message):
            tomorrow = datetime.now(timezone.utc) + timedelta(days=1)
            return tomorrow.replace(hour=0, minute=0, second=5, microsecond=0).timestamp() - time.time()
        return min(900, 60 * 2 ** min(attempt, 4))
    return 2 ** attempt


# Wait only during unattended benchmark runs.
def cooldown(provider, delay=0):
    from .ingestion import write_bytes
    folder = _wait_path.get()
    if not folder:
        return
    path = folder / f"{provider}.retry"
    if delay:
        write_bytes(path, str(time.time() + delay).encode())
    if path.exists():
        remaining = float(path.read_text()) - time.time()
        if remaining > 0:
            print(f"{provider} paused for {remaining:.1f}s before retry.", flush=True)
            started = time.perf_counter()
            time.sleep(remaining)
            record(wait_seconds=time.perf_counter() - started, provider=provider)


# Retry transient failures without disclosing secrets.
def request(provider, send):
    from openai import APIError
    cooldown(provider)
    attempt = 0
    while True:
        try:
            return send()
        except (httpx.HTTPError, APIError) as exc:
            response = getattr(exc, "response", None)
            status = response.status_code if response is not None else 0
            retryable = status in (0, 408, 429, 500, 502, 503, 504)
            record(provider=provider, failure=status, attempt=attempt + 1)
            if not _wait_path.get() or not retryable or (attempt >= 2 and status != 429):
                detail = str(status) if status else "network or timeout"
                raise ProviderError(f"{provider} request failed ({detail}). Check credentials, quota and network.") from None
            cooldown(provider, retry_delay(response, provider, attempt))
            attempt += 1


# Describe settings for both model types.
def chat_settings(name, limit=512):
    if name == LOCAL:
        return {"provider": "ollama", "chat_model": name, "temperature": 0, "max_output_tokens": limit}
    if name not in MODELS:
        raise ValueError("Unknown CHAT_MODEL. Check backend/.env.")
    provider, model = MODELS[name]
    return {"provider": provider, "chat_model": model, "temperature": 0, "max_output_tokens": limit,
            "reasoning_effort": "low" if name.startswith("gpt_oss") else None,
            "enable_thinking": None if name.startswith("gpt_oss") else False}


# Build one model for both prompts.
def create_chat(name, limit=512, context=8192, threads=None):
    if name == LOCAL:
        from langchain_ollama import ChatOllama
        return ChatOllama(model=name, temperature=0, num_ctx=context, num_predict=limit, num_thread=threads)
    from langchain_core.runnables import RunnableLambda
    from langchain_openai import ChatOpenAI
    settings = chat_settings(name, limit)
    provider = settings["provider"]
    base, key = connection(provider)
    extra = {}
    if settings["reasoning_effort"]:
        extra["reasoning_effort"] = settings["reasoning_effort"]
    else:
        extra["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}
    client = ChatOpenAI(model=settings["chat_model"], api_key=key, base_url=base + "/v1",
                        temperature=0, max_tokens=limit, max_retries=0, timeout=90, **extra)

    # Extract final text and usage only.
    def invoke(prompt):
        try:
            message = request(provider, lambda: client.invoke(prompt))
        except ProviderError:
            raise
        except Exception:
            raise ProviderError(f"{provider} returned an unexpected chat response.") from None
        usage = message.usage_metadata or {}
        finish = message.response_metadata.get("finish_reason")
        record(provider=provider, model=name, input_tokens=usage.get("input_tokens"),
               output_tokens=usage.get("output_tokens"), finish=finish)
        if finish == "length" and not message.content and _wait_path.get():
            # A truncated answer is a quality failure.
            return ""
        if not isinstance(message.content, str) or not message.content.strip():
            raise ProviderError(f"{provider} returned no answer. Check the output token limit.")
        return message.content

    model = RunnableLambda(invoke)
    model.scripture_settings = settings
    return model
