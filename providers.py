"""Small stdlib-only adapters for local and hosted chat models."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any


OLLAMA_URL = "http://localhost:11434/api/chat"
OPENAI_URL = "https://api.openai.com/v1/chat/completions"
OLLAMA_TAGS_URL = "http://127.0.0.1:11434/api/tags"
_discovered_local_model = ""
_cooldowns: dict[str, float] = {}


class ProviderError(RuntimeError):
    """A concise, safe-to-display provider failure."""

    def __init__(self, message: str, *, model: str | None = None) -> None:
        super().__init__(message)
        self.model = model
        self.input_tokens: int | None = None
        self.output_tokens: int | None = None


def settings() -> dict[str, Any]:
    """Return effective model names and whether each provider is configured."""
    local_model = os.environ.get("OLLAMA_MODEL", "").strip() or _discovered_local_model
    cloud_model = os.environ.get("OPENAI_MODEL", "").strip()
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    return {
        "local_model": local_model,
        "cloud_model": cloud_model,
        "local_configured": bool(local_model),
        "cloud_configured": bool(cloud_model and api_key),
    }


def discover_local_model() -> str:
    """Choose the first installed Ollama model when no model was specified."""
    global _discovered_local_model
    explicit = os.environ.get("OLLAMA_MODEL", "").strip()
    if explicit:
        _discovered_local_model = explicit
        return explicit
    _discovered_local_model = ""
    request = urllib.request.Request(OLLAMA_TAGS_URL, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=1) as response:
            payload = json.loads(response.read().decode("utf-8"))
        models = payload.get("models", []) if isinstance(payload, dict) else []
        if models and isinstance(models[0], dict):
            _discovered_local_model = str(models[0].get("name") or models[0].get("model") or "").strip()
    except (urllib.error.URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError):
        pass
    return _discovered_local_model


def generate(
    tier: str,
    prompt: str,
    mode: str,
    stage: str,
    context: dict[str, Any],
    max_output_tokens: int,
) -> dict[str, Any]:
    """Generate a stage result, with deterministic offline demo behavior."""
    if tier not in ("local", "cloud"):
        raise ProviderError("Unknown provider tier")
    if mode not in ("demo", "live"):
        raise ProviderError("Unknown provider mode")
    if stage not in ("extract", "compose"):
        raise ProviderError("Unknown processing stage")
    if mode == "demo":
        return _demo(tier, prompt, stage, context)
    return _live(tier, prompt, stage, context, max_output_tokens)


def _demo(tier: str, prompt: str, stage: str, context: dict[str, Any]) -> dict[str, Any]:
    model = f"demo-{tier}/simulated"
    if stage == "extract":
        items = context.get("evidence", [])
        by_id = {str(item.get("id")): item for item in items if isinstance(item, dict)}
        required = {
            str(item_id) for item_id in context.get("required_ids", [])
        } if isinstance(context.get("required_ids", []), list) else set()
        limit = context.get("selection_limit", 3)
        try:
            limit = max(0, int(limit))
        except (TypeError, ValueError):
            limit = 3
        # Evidence is passed in rank order. Keep every required item, then use
        # remaining slots for the highest-ranked available candidates.
        ids = [str(item.get("id")) for item in items if isinstance(item, dict)]
        chosen_ids = [item_id for item_id in ids if item_id in required]
        goal_words: set[str] = set()
        goal_match = re.search(r"(?m)^Goal: (.+)$", prompt)
        if goal_match:
            try:
                goal = json.loads(goal_match.group(1))
                if isinstance(goal, str):
                    goal_words = set(re.findall(r"\b\w{3,}\b", goal.casefold()))
            except json.JSONDecodeError:
                pass
        for item_id in ids:
            if item_id in chosen_ids or len(chosen_ids) >= max(limit, len(required)):
                continue
            text = str(by_id.get(item_id, {}).get("text", ""))
            if goal_words and goal_words.intersection(re.findall(r"\b\w{3,}\b", text.casefold())):
                chosen_ids.append(item_id)
        evidence = [
            {"id": str(item_id), "quote": str(by_id[str(item_id)].get("text", ""))}
            for item_id in chosen_ids
            if str(item_id) in by_id and str(by_id[str(item_id)].get("text", ""))
        ]
        result = {"evidence": evidence}
    else:
        selected = context.get("selected", [])
        chosen = [item for item in selected if isinstance(item, dict)]
        # Simulate a small model's omission so the caller can exercise its
        # adaptive retry path. The hosted tier covers every selected item.
        if tier == "local" and len(chosen) >= 3:
            chosen = chosen[:-1]
        result = {
            "findings": [
                {"id": str(item.get("id", "")), "quote": str(item.get("text", ""))}
                for item in chosen
            ],
            "open_items": [],
        }
    content = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    return {
        "text": content,
        "input_tokens": _estimate_tokens(prompt),
        "output_tokens": _estimate_tokens(content),
        "model": model,
    }


def _live(
    tier: str,
    prompt: str,
    stage: str,
    context: dict[str, Any],
    max_output_tokens: int,
) -> dict[str, Any]:
    config = settings()
    if tier == "local":
        model = config["local_model"]
        if not model:
            raise _zero_usage_error("No local Ollama model is installed or configured", model=model)
        url = OLLAMA_URL
        headers = {"Content-Type": "application/json"}
        body = {
            "model": model,
            "stream": False,
            "format": _ollama_schema(stage),
            "messages": _messages(prompt),
            "options": {"num_predict": max(1, int(max_output_tokens)), "temperature": 0},
        }
        if os.environ.get("RELAY_OLLAMA_CPU") == "1":
            body["options"].update(num_gpu=0, num_ctx=4096)
    else:
        model = config["cloud_model"]
        api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not api_key or not model:
            raise _zero_usage_error("OPENAI_API_KEY and OPENAI_MODEL are required", model=model or None)
        url = OPENAI_URL
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}
        body = {
            "model": model,
            "messages": _messages(prompt),
            "max_completion_tokens": max(1, int(max_output_tokens)),
            "response_format": {"type": "json_object"},
        }

    cooldown_until = _cooldowns.get(tier, 0.0)
    now = time.monotonic()
    if cooldown_until > now:
        retry_seconds = max(1, int(cooldown_until - now + 0.999))
        raise _zero_usage_error(
            f"Provider rate limit cooldown active; retry in {retry_seconds}s",
            model=model,
        )
    _cooldowns.pop(tier, None)

    request = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        timeout = 420 if tier == "local" and os.environ.get("RELAY_OLLAMA_CPU") == "1" else 90
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            retry_after = exc.headers.get("Retry-After", "").strip()
            delay = _retry_after_seconds(retry_after)
            _cooldowns[tier] = time.monotonic() + delay
            detail = f"Provider rate limited the request (HTTP 429); retry after {retry_after or f'{delay:g}s'}"
        elif exc.code in (401, 403):
            detail = f"Provider authentication failed (HTTP {exc.code})"
        else:
            detail = f"Provider request failed (HTTP {exc.code})"
        raise ProviderError(detail, model=model) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ProviderError("Provider is unavailable or timed out", model=model) from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ProviderError("Provider returned an invalid response", model=model) from None

    try:
        if tier == "local":
            text = payload["message"]["content"]
            input_tokens = payload.get("prompt_eval_count")
            output_tokens = payload.get("eval_count")
        else:
            text = payload["choices"][0]["message"]["content"]
            usage = payload.get("usage") or {}
            input_tokens = usage.get("prompt_tokens")
            output_tokens = usage.get("completion_tokens")
        if not isinstance(text, str):
            raise TypeError
    except (KeyError, IndexError, TypeError):
        raise ProviderError("Provider returned an unexpected response", model=model) from None
    return {
        "text": text,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "model": payload.get("model", model),
    }


def _ollama_schema(stage: str) -> dict:
    record = {"type": "object", "required": ["id", "quote"],
              "properties": {"id": {"type": "string"}, "quote": {"type": "string"}},
              "additionalProperties": False}
    key = "evidence" if stage == "extract" else "findings"
    props = {key: {"type": "array", "items": record, "minItems": 1, "maxItems": 3}}
    if stage == "compose":
        props["open_items"] = {"type": "array", "maxItems": 0, "items": {"type": "string"}}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def _messages(prompt: str) -> list[dict[str, str]]:
    """The runtime compiles all instructions and evidence into this one prompt."""
    return [{"role": "user", "content": prompt}]


def _retry_after_seconds(value: str) -> float:
    try:
        seconds = float(value)
        if seconds >= 0:
            return seconds
    except (TypeError, ValueError):
        pass
    if value:
        try:
            when = parsedate_to_datetime(value)
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            pass
    return 60.0


def _zero_usage_error(message: str, *, model: str | None) -> ProviderError:
    error = ProviderError(message, model=model)
    error.input_tokens = 0
    error.output_tokens = 0
    return error


def _estimate_tokens(text: str) -> int:
    # Stable offline estimate; live providers return their own usage when available.
    return max(1, (len(text) + 3) // 4)
