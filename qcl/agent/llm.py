"""Minimal OpenAI-compatible chat client (urllib only, no SDK).

Works with DeepSeek (https://api.deepseek.com/v1) or any compatible endpoint.
The agent only ever asks for a JSON object; the caller validates it.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request


def _secret(name: str) -> str | None:
    """Read from Streamlit secrets first (Cloud), then environment."""
    try:
        import streamlit as st  # local import: core tests must not require streamlit

        value = st.secrets.get(name)
        if value:
            return str(value)
    except Exception:  # noqa: BLE001 - not running inside Streamlit
        pass
    return os.environ.get(name)


def load_config() -> dict | None:
    key = _secret("DEEPSEEK_API_KEY") or _secret("OPENAI_API_KEY")
    if not key:
        return None
    if _secret("DEEPSEEK_API_KEY"):
        base = _secret("DEEPSEEK_BASE_URL") or "https://api.deepseek.com/v1"
        model = _secret("DEEPSEEK_MODEL") or "deepseek-chat"
    else:
        base = _secret("OPENAI_BASE_URL") or "https://api.openai.com/v1"
        model = _secret("OPENAI_MODEL") or "gpt-4o-mini"
    return {"api_key": key, "base_url": base.rstrip("/"), "model": model}


def chat_json(messages: list[dict], temperature: float = 0.3, timeout: int = 90) -> tuple[dict, dict]:
    cfg = load_config()
    if cfg is None:
        raise RuntimeError("no LLM API key configured")

    payload = {
        "model": cfg["model"],
        "messages": messages,
        "temperature": temperature,
        "response_format": {"type": "json_object"},
    }
    request = urllib.request.Request(
        f"{cfg['base_url']}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg['api_key']}",
        },
        method="POST",
    )
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = json.loads(response.read().decode("utf-8"))
    latency = (time.perf_counter() - started) * 1000

    content = body["choices"][0]["message"]["content"]
    usage = body.get("usage", {})
    meta = {
        "model": cfg["model"],
        "latency_ms": round(latency, 1),
        "tokens_in": usage.get("prompt_tokens"),
        "tokens_out": usage.get("completion_tokens"),
    }
    return json.loads(content), meta
