"""Small stdlib-only adapters for local and hosted chat models."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any


OLLAMA_URL = "http://localhost:11434/api/chat"
OPENAI_URL = "https://api.openai.com/v1/chat/completions"
OLLAMA_TAGS_URL = "http://127.0.0.1:11434/api/tags"
RELAY_ENV_KEYS = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "groq": "GROQ_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
}
RELAY_LABELS = {
    "ollama": "Ollama",
    "anthropic": "Anthropic Claude",
    "openai": "OpenAI",
    "gemini": "Google Gemini",
    "groq": "Groq",
    "openrouter": "OpenRouter",
}
OPENAI_COMPAT_URLS = {
    "openai": OPENAI_URL,
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
}
_discovered_local_model = ""
_installed_local_models: list[str] = []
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
        "local_models": list(_installed_local_models),
        "cloud_model": cloud_model,
        "local_configured": bool(local_model),
        "cloud_configured": bool(cloud_model and api_key),
        "server_providers": server_providers(),
    }


def server_providers() -> dict[str, bool]:
    """Return which cloud providers have an API key set in the server environment."""
    return {
        provider: bool(os.environ.get(env_name, "").strip())
        for provider, env_name in RELAY_ENV_KEYS.items()
    }


def discover_local_model() -> str:
    """Choose the first installed Ollama model when no model was specified."""
    global _discovered_local_model, _installed_local_models
    explicit = os.environ.get("OLLAMA_MODEL", "").strip()
    _discovered_local_model = ""
    _installed_local_models = []
    request = urllib.request.Request(OLLAMA_TAGS_URL, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=1) as response:
            payload = json.loads(response.read().decode("utf-8"))
        models = payload.get("models", []) if isinstance(payload, dict) else []
        if not isinstance(models, list):
            models = []
        _installed_local_models = list(dict.fromkeys(
            name for item in models[:40] if isinstance(item, dict)
            if re.fullmatch(r"[a-zA-Z0-9._:/-]{1,120}", name := str(item.get("name") or item.get("model") or "").strip())
        ))
        if _installed_local_models:
            _discovered_local_model = _installed_local_models[0]
    except (urllib.error.URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError):
        pass
    if explicit:
        _discovered_local_model = explicit
        if explicit not in _installed_local_models:
            _installed_local_models.insert(0, explicit)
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


def _strip_json_fence(text: str) -> str:
    stripped = text.strip()
    match = re.match(r"^```(?:json)?\s*([\s\S]*?)\s*```$", stripped, re.IGNORECASE)
    return match.group(1).strip() if match else stripped


def _http_error_detail(provider: str, exc: urllib.error.HTTPError) -> str:
    label = RELAY_LABELS.get(provider, provider)
    detail = ""
    try:
        raw = exc.read().decode("utf-8", errors="replace")
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            err = parsed.get("error")
            detail = (err.get("message") if isinstance(err, dict) else None) or parsed.get("message") or ""
    except (OSError, ValueError, TypeError):
        pass
    clean = str(detail).strip()[:180]
    suffix = f" {clean}" if clean else ""
    if exc.code in (401, 403):
        return f"{label} rejected the API key (HTTP {exc.code}).{suffix}"
    if exc.code == 429:
        return f"{label} rate-limited this request (HTTP 429).{suffix}"
    return f"{label} request failed (HTTP {exc.code}).{suffix}"


def _relay_request(provider: str, url: str, headers: dict[str, str], body: dict[str, Any],
                   model: str, timeout: int = 45) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        open_request = (urllib.request.build_opener(_NoRedirect()).open
                        if provider == "openrouter" else urllib.request.urlopen)
        with open_request(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        message = (f"OpenRouter request failed (HTTP {exc.code})." if provider == "openrouter"
                   else _http_error_detail(provider, exc))
        err = ProviderError(message, model=model)
        err.http_status = exc.code if 400 <= exc.code < 600 else 502  # type: ignore[attr-defined]
        raise err from None
    except (urllib.error.URLError, TimeoutError, OSError):
        err = ProviderError(f"{RELAY_LABELS.get(provider, provider)} is unavailable or timed out.", model=model)
        err.http_status = 504  # type: ignore[attr-defined]
        raise err from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        err = ProviderError(f"{RELAY_LABELS.get(provider, provider)} returned an invalid response.", model=model)
        err.http_status = 502  # type: ignore[attr-defined]
        raise err from None


OPENROUTER_API = "https://openrouter.ai/api/v1"
ZERO_COST_ERROR = "Strict Zero Cost could not verify a free text route. Try Auto Free, a listed verified free model, or a local model."
ZERO_PRICE_FIELDS = ("prompt", "completion", "request", "input_cache_read", "input_cache_write")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _openrouter_metadata(path, key=None):
    headers = {"Accept": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    request = urllib.request.Request(OPENROUTER_API + path, headers=headers)
    with urllib.request.build_opener(_NoRedirect()).open(request, timeout=6) as response:
        raw = response.read(4 * 1024 * 1024 + 1)
        if len(raw) > 4 * 1024 * 1024:
            raise ValueError("Metadata response too large.")
        return json.loads(raw)


def openrouter_key_status(api_key):
    if not isinstance(api_key, str) or not re.fullmatch(r"[!-~]{1,2048}", api_key):
        raise ValueError("Enter a valid OpenRouter API key.")
    try:
        data = _openrouter_metadata("/key", api_key)["data"]
        if not isinstance(data, dict) or not isinstance(data.get("is_free_tier"), bool):
            return {"state": "unavailable"}
        if data.get("is_management_key") or data.get("is_provisioning_key"):
            return {"state": "rejected"}
        return {"state": "validated"}
    except urllib.error.HTTPError as exc:
        return {"state": "rejected" if exc.code in (401, 403) else "unavailable"}
    except (OSError, ValueError, TypeError, KeyError):
        return {"state": "unavailable"}


def _verified_free_model(model):
    # Auto Free's provider contract restricts it to free routes.
    if model == "openrouter/free":
        return True
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*/[a-zA-Z0-9][a-zA-Z0-9._-]*:free", model):
        return False
    try:
        rows = _openrouter_metadata("/models")["data"]
        matches = [row for row in rows if isinstance(row, dict) and row.get("id") == model]
        if len(matches) != 1:
            return False
        row = matches[0]
        architecture = row["architecture"]
        prices = row["pricing"]
        if not isinstance(prices, dict):
            return False
        def zero(value):
            return type(value) in (str, int, float) and bool(
                re.fullmatch(r"0+(?:\.0+)?(?:e[+-]?\d+)?", str(value), re.ASCII | re.I)
            )
        return (
            isinstance(architecture["input_modalities"], list) and "text" in architecture["input_modalities"]
            and isinstance(architecture["output_modalities"], list) and "text" in architecture["output_modalities"]
            and (("endpoints" not in row) or (isinstance(row["endpoints"], list)
                 and "/api/v1/chat/completions" in row["endpoints"]))
            and all(zero(prices.get(field)) for field in ZERO_PRICE_FIELDS)
            and prices.get("overrides", []) == []
            and all(zero(value) for field, value in prices.items() if field != "overrides")
        )
    except (OSError, ValueError, TypeError, KeyError):
        return False


def openrouter_free_route(provider, model):
    return provider == "openrouter" and (model == "openrouter/free"
                                         or (not model.startswith("~") and model.endswith(":free")))


def relay_stage(
    provider: str,
    model: str,
    prompt: str,
    max_output_tokens: int,
    stage: str = "extract",
    api_key: str | None = None,
    strict_zero_cost: bool = False,
) -> dict[str, Any]:
    """Execute one workbench stage against Ollama or a cloud provider."""
    provider = provider.strip()
    model = model.strip()
    alias = provider == "openrouter" and len(model) <= 120 and re.fullmatch(
        r"~[a-zA-Z0-9._-]+/[a-zA-Z0-9._:-]+", model
    )
    if not alias and not re.fullmatch(r"[a-zA-Z0-9._:/-]{1,120}", model):
        raise ValueError("Enter a valid model identifier.")
    if not prompt or len(prompt) > 50000:
        raise ValueError("Prompt must be between 1 and 50,000 characters.")
    limit = max(32, min(4096, int(max_output_tokens)))
    guarded = provider == "openrouter" and strict_zero_cost or openrouter_free_route(provider, model)
    if strict_zero_cost and provider not in ("openrouter", "ollama"):
        raise ValueError(ZERO_COST_ERROR)

    if provider == "ollama":
        resolved = model if model != "auto" else (settings()["local_model"] or discover_local_model())
        if not resolved:
            err = ProviderError("No local Ollama model is installed or configured.", model=None)
            err.http_status = 400  # type: ignore[attr-defined]
            raise err
        body: dict[str, Any] = {
            "model": resolved,
            "stream": False,
            "messages": _messages(prompt),
            "options": {"num_predict": limit, "temperature": 0},
        }
        if stage in ("extract", "compose"):
            body["format"] = _ollama_schema(stage)
        else:
            body["format"] = "json"
        if os.environ.get("RELAY_OLLAMA_CPU") == "1":
            body["options"].update(num_gpu=0, num_ctx=4096)
        timeout = 420 if os.environ.get("RELAY_OLLAMA_CPU") == "1" else 90
        payload = _relay_request("ollama", OLLAMA_URL, {"Content-Type": "application/json"}, body, resolved, timeout)
        text = payload.get("message", {}).get("content", "")
        return {
            "text": _strip_json_fence(text if isinstance(text, str) else ""),
            "input_tokens": payload.get("prompt_eval_count"),
            "output_tokens": payload.get("eval_count"),
            "model": payload.get("model", resolved),
            "auth_source": "local",
        }

    if provider not in RELAY_ENV_KEYS:
        raise ValueError("Choose a supported model provider.")
    if api_key is not None and not isinstance(api_key, str):
        raise ValueError("Enter a valid API key.")
    user_key = (api_key or "").strip()
    key = user_key or os.environ.get(RELAY_ENV_KEYS[provider], "").strip()
    if not key:
        err = ProviderError(f"Link your {RELAY_LABELS[provider]} API key to unlock {model}.", model=model)
        err.http_status = 401  # type: ignore[attr-defined]
        raise err
    if guarded and not _verified_free_model(model):
        raise ValueError(ZERO_COST_ERROR)

    system_prompt = "Return only a single valid JSON object with no markdown fences or extra text."
    if provider == "anthropic":
        payload = _relay_request(
            provider,
            "https://api.anthropic.com/v1/messages",
            {
                "Content-Type": "application/json",
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
            },
            {
                "model": model,
                "max_tokens": limit,
                "temperature": 0,
                "system": system_prompt,
                "messages": [{"role": "user", "content": prompt}],
            },
            model,
        )
        parts = payload.get("content") or []
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict) and p.get("type") == "text")
        usage = payload.get("usage") or {}
        return {
            "text": _strip_json_fence(text),
            "input_tokens": usage.get("input_tokens"),
            "output_tokens": usage.get("output_tokens"),
            "model": payload.get("model", model),
            "auth_source": "byok" if user_key else "server",
        }

    if provider == "gemini":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(model, safe='')}:generateContent"
        payload = _relay_request(
            provider,
            url,
            {"Content-Type": "application/json", "x-goog-api-key": key},
            {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0, "maxOutputTokens": limit, "responseMimeType": "application/json"},
            },
            model,
        )
        candidates = payload.get("candidates") or []
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
        usage = payload.get("usageMetadata") or {}
        return {
            "text": _strip_json_fence(text),
            "input_tokens": usage.get("promptTokenCount"),
            "output_tokens": usage.get("candidatesTokenCount"),
            "model": payload.get("modelVersion", model),
            "auth_source": "byok" if user_key else "server",
        }

    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
    compat_body: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
    }
    if provider == "openai":
        compat_body["max_completion_tokens"] = limit
        compat_body["response_format"] = {"type": "json_object"}
    elif provider == "groq":
        compat_body["max_tokens"] = limit
        compat_body["temperature"] = 0
        compat_body["response_format"] = {"type": "json_object"}
    else:
        headers["HTTP-Referer"] = "https://relay-adaptive-runtime.vercel.app"
        headers["X-Title"] = "Relay Adaptive Runtime"
        compat_body["max_tokens"] = limit
        compat_body["temperature"] = 0

    if provider == "openrouter" and model == "openrouter/free":
        compat_body["response_format"] = {"type": "json_object"}
    if guarded:
        compat_body["provider"] = {
            "allow_fallbacks": False,
            "max_price": dict.fromkeys(("prompt", "completion", "request", "image", "audio"), 0),
        }
        compat_body["plugins"] = [
            {"id": name, "enabled": False} for name in ("web", "file-parser", "response-healing")
        ]
    try:
        payload = _relay_request(provider, OPENAI_COMPAT_URLS[provider], headers, compat_body, model)
    except ProviderError as exc:
        if guarded:
            exc.args = (f"{exc} Free cloud could not complete this request. Try another verified free model or a local model.",)
        raise
    choices = payload.get("choices") or []
    content = choices[0].get("message", {}).get("content", "") if choices else ""
    usage = payload.get("usage") or {}
    return {
        "text": _strip_json_fence(content if isinstance(content, str) else ""),
        "input_tokens": usage.get("prompt_tokens"),
        "output_tokens": usage.get("completion_tokens"),
        "model": payload.get("model", model),
        "auth_source": "byok" if user_key else "server",
    }
