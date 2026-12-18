"""Small stdlib-only adapters for local and hosted chat models."""

from __future__ import annotations

import http.client
import relay_cancel
import ram_engine
import math
from email.utils import parsedate_to_datetime
import base64
import binascii
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable


OLLAMA_URL = "http://localhost:11434/api/chat"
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
    "openai": "https://api.openai.com/v1/chat/completions",
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
}
_discovered_local_model = ""
_installed_local_models: list[str] = []
_installed_local_versions: dict[str, str] = {}


class ProviderError(RuntimeError):
    """A concise, safe-to-display provider failure."""

    def __init__(self, message: str, *, model: str | None = None) -> None:
        super().__init__(message)
        self.model = model
        self.input_tokens: int | None = None
        self.output_tokens: int | None = None
        self.code: str | None = None


def settings() -> dict[str, Any]:
    """Return effective model names and whether each provider is configured."""
    local_model = os.environ.get("OLLAMA_MODEL", "").strip() or _discovered_local_model
    cloud_model = os.environ.get("OPENAI_MODEL", "").strip()
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    return {
        "local_model": local_model,
        "local_models": list(_installed_local_models),
        "local_model_versions": dict(_installed_local_versions),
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


def _ollama_tags() -> dict[str, str | None]:
    """Return exact model names and only complete, unambiguous Ollama digests."""
    try:
        request = urllib.request.Request(OLLAMA_TAGS_URL, method="GET")
        with urllib.request.urlopen(request, timeout=1) as response:
            payload = json.loads(response.read().decode("utf-8"))
        models = payload.get("models") if isinstance(payload, dict) else None
        if not isinstance(models, list):
            return {}
        entries: dict[str, str | None] = {}
        for item in models:
            if not isinstance(item, dict):
                continue
            name = item.get("name") or item.get("model")
            if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9._:/-]{1,120}", name):
                continue
            digest = item.get("digest")
            match = re.fullmatch(r"(?:sha256:)?([a-fA-F0-9]{64})", digest) if isinstance(digest, str) else None
            version = "sha256:" + match.group(1).lower() if match else None
            if item.get("model") and item["model"] != name or (name in entries and entries[name] != version):
                version = None
            entries[name] = version
        return entries
    except (urllib.error.URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}


def discover_local_model() -> str:
    """Choose the first installed Ollama model when no model was specified."""
    global _discovered_local_model, _installed_local_models, _installed_local_versions
    tags = _ollama_tags()
    _installed_local_models = list(tags)
    _installed_local_versions = {name: digest for name, digest in tags.items() if digest}
    previous = _discovered_local_model if _discovered_local_model in tags else ""
    _discovered_local_model = os.environ.get("OLLAMA_MODEL", "").strip() or previous or next(iter(tags), "")
    return _discovered_local_model


def _strip_json_fence(text: str) -> str:
    stripped = text.strip()
    match = re.match(r"^```(?:json)?\s*([\s\S]*?)\s*```$", stripped, re.IGNORECASE)
    return match.group(1).strip() if match else stripped


def _http_error_detail(provider: str, exc: urllib.error.HTTPError) -> tuple[str, str | None]:
    label = RELAY_LABELS.get(provider, provider)
    detail = ""
    code = None
    try:
        raw = exc.read(65_537)
        parsed = json.loads(raw) if len(raw) <= 65_536 else None
        if isinstance(parsed, dict):
            err = parsed.get("error")
            if (provider in ("openai", "groq") and exc.code == 400 and isinstance(err, dict)
                    and err.get("code") == "context_length_exceeded"):
                code = "MODEL_CONTEXT_LIMIT"
            detail = (err.get("message") if isinstance(err, dict) else None) or parsed.get("message") or ""
    except (OSError, ValueError, TypeError):
        pass
    clean = str(detail).strip()[:180]
    suffix = f" {clean}" if clean else ""
    if exc.code in (401, 403):
        return f"{label} rejected the API key (HTTP {exc.code}).{suffix}", None
    if exc.code == 429:
        return f"{label} rate-limited this request (HTTP 429).{suffix}", (
            "MODEL_QUOTA_LIMIT" if provider in ("openai", "groq", "gemini", "anthropic") else None
        )
    return f"{label} request failed (HTTP {exc.code}).{suffix}", code


def _stream_reply(response, on_text, *, ollama=False, provider=None, requested=None):
    """Read bounded Ollama NDJSON or OpenAI-compatible SSE. Ignore reasoning and tool fields."""
    remaining = 8_000_000
    parts, usage, model, finish = [], {}, None, None
    while True:
        raw = response.readline(remaining + 1)
        if not raw and provider == "gemini" and finish:
            return {"modelVersion": model or requested, "usageMetadata": usage,
                    "candidates": [{"finishReason": finish, "content": {"parts": [{"text": "".join(parts)}]}}]}
        remaining -= len(raw)
        if not raw or remaining < 0:
            raise ValueError("Incomplete or oversized stream")
        line = raw.strip()
        if not line:
            continue
        if not ollama:
            if not line.startswith(b"data:"):
                continue
            line = line[5:].strip()
            if line == b"[DONE]":
                if provider in ("gemini", "anthropic") or not (model or requested) or finish in (None, "error"):
                    raise ValueError("Missing completion")
                return {"model": model or requested, "usage": usage, "choices": [
                    {"message": {"content": "".join(parts)}, "finish_reason": finish}]}
        item = json.loads(line)
        if not isinstance(item, dict) or "error" in item:
            raise ValueError("Invalid stream")
        if provider == "gemini":
            model = item.get("modelVersion") or model
            usage.update(item.get("usageMetadata") or {})
            candidate = (item.get("candidates") or [{}])[0]
            finish = candidate.get("finishReason") or finish
            content = candidate.get("content") or {}
            message = {"content": "".join(part.get("text", "") for part in content.get("parts", [])
                                           if not part.get("thought"))}
        elif provider == "anthropic":
            kind = item.get("type")
            delta = item.get("delta") or {}
            if kind == "message_start":
                model = item["message"].get("model")
                usage.update(item["message"].get("usage") or {})
            elif kind == "message_delta":
                finish = delta.get("stop_reason") or finish
                usage.update(item.get("usage") or {})
            elif kind == "message_stop" and finish:
                return {"model": model or requested, "usage": usage, "stop_reason": finish,
                        "content": [{"type": "text", "text": "".join(parts)}]}
            message = {"content": delta.get("text") if delta.get("type") == "text_delta" else None}
        elif ollama:
            message = item.get("message", {})
        else:
            if item.get("model"):
                model = item["model"]
            usage = item.get("usage") or (item.get("x_groq") or {}).get("usage") or usage
            choices = item.get("choices")
            if not choices:
                continue
            if not isinstance(choices, list) or not isinstance(choices[0], dict):
                raise ValueError("Invalid choice")
            message = choices[0].get("delta", {})
            finish = choices[0].get("finish_reason") or finish
        if not isinstance(message, dict):
            raise ValueError("Invalid message")
        content = message.get("content")
        if content is not None and not isinstance(content, str):
            raise ValueError("Invalid content")
        if content:
            parts.append(content)
            on_text(content)
        if ollama and item.get("done") is True:
            item["message"] = {"content": "".join(parts)}
            return item


def _local_ollama_with_progress(body: dict[str, Any], model: str, timeout: int,
                                progress: Callable[[str], None], on_text=None) -> dict[str, Any]:
    # Fixed, local upstream only. No redirects, proxy, credentials or event payloads.
    target = urllib.parse.urlsplit(OLLAMA_URL)
    if target.scheme != "http" or target.hostname not in ("localhost", "127.0.0.1"):
        raise ValueError("Ollama progress is available only with a local model server.")
    conn = http.client.HTTPConnection(target.hostname, target.port or 11434, timeout=timeout)
    phase = "connecting"
    def report(value: str):
        nonlocal phase
        phase = value
        progress(value)
    try:
        report("connecting")
        conn.connect()
        relay_cancel.track(conn)
        report("connected")
        report("sending")
        conn.request("POST", target.path, json.dumps(body).encode(), {"Content-Type": "application/json"})
        report("waiting")
        response = conn.getresponse()
        if not 200 <= response.status < 300:
            err = ProviderError(f"Ollama rejected the request (HTTP {response.status}).", model=model)
            err.http_status = response.status if 400 <= response.status < 600 else 502
            raise err
        report("receiving")
        if on_text and "application/json" not in response.getheader("Content-Type", ""):
            return _stream_reply(response, on_text, ollama=True)
        raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("Ollama response exceeded the size limit.")
        parsed = json.loads(raw)
        if not isinstance(parsed, dict) or not isinstance(parsed.get("message"), dict):
            raise ValueError("Ollama response was not a chat message.")
        return parsed
    except (OSError, http.client.HTTPException) as exc:
        message = {
            "connecting": "Could not connect to Ollama. Check that the local Ollama service is running.",
            "sending": "Connected to Ollama, but could not send the request.",
            "waiting": "Connected to Ollama and sent the request, but no response arrived.",
            "receiving": "The connection closed or timed out while reading Ollama’s response.",
        }.get(phase, "The local Ollama connection failed.")
        err = ProviderError(message, model=model)
        err.http_status = 504 if isinstance(exc, TimeoutError) else 502
        raise err from None
    except (ValueError, UnicodeError):
        err = ProviderError("Ollama returned an invalid response.", model=model)
        err.http_status = 502
        raise err from None
    finally:
        conn.close()


def _openrouter_throttle(exc: urllib.error.HTTPError) -> dict[str, Any]:
    source = None
    try:
        raw = exc.read(65_537)
        if len(raw) <= 65_536:
            source = json.loads(raw)["error"]["metadata"]["limit_source"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    scope = ("account" if source == "openrouter_free_tier_per_minute" else
             "upstream" if source == "upstream_provider_shared_pool" else "unknown")
    now = time.time()
    retry = exc.headers.get("Retry-After", "") if exc.headers else ""
    reset = exc.headers.get("X-RateLimit-Reset", "") if exc.headers else ""
    delays = []
    if re.fullmatch(r"[0-9]{1,6}", retry):
        delays.append(int(retry))
    elif re.match(r"^[A-Za-z]{3}, ", retry):
        try:
            delays.append(math.ceil(parsedate_to_datetime(retry).timestamp() - now))
        except (TypeError, ValueError, OSError, OverflowError):
            pass
    if scope == "account" and re.fullmatch(r"[0-9]{13}", reset):
        delays.append(math.ceil(int(reset) / 1000 - now))
    seconds = max((n for n in delays if 0 < n <= 604800), default=None)
    message = {
        "account": "Your OpenRouter free request limit was reached (HTTP 429). Other free OpenRouter models share this limit.",
        "upstream": "The provider serving this OpenRouter model is temporarily rate-limited (HTTP 429).",
        "unknown": "OpenRouter returned HTTP 429 without identifying which limit was reached.",
    }[scope]
    return {"code": "OPENROUTER_THROTTLED", "rate_limit_scope": scope, "retry_after_seconds": seconds,
            "error": message + (f" Wait at least {seconds} seconds before retrying." if seconds else " Try again later.")}


def _relay_request(provider: str, url: str, headers: dict[str, str], body: dict[str, Any],
                   model: str, timeout: int = 45, *, on_text=None) -> dict[str, Any]:
    if on_text:
        if provider == "gemini":
            url = url.replace(":generateContent", ":streamGenerateContent?alt=sse")
        else:
            body["stream"] = True
            if provider in ("openrouter", "openai"):
                body["stream_options"] = {"include_usage": True}
    request = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        image_request = (any("inlineData" in part for part in body["contents"][0]["parts"])
                         if provider == "gemini" else
                         any(isinstance(message.get("content"), list) for message in body.get("messages", [])))
        handlers = relay_cancel.https_handlers()
        open_request = (urllib.request.build_opener(_NoRedirect(), *handlers).open
                        if handlers or on_text or provider == "openrouter" or image_request else urllib.request.urlopen)
        with open_request(request, timeout=timeout) as response:
            if on_text and "text/event-stream" in response.headers.get("Content-Type", ""):
                return _stream_reply(response, on_text, provider=provider, requested=model)
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if provider == "openrouter" and exc.code == 429:
            throttle = _openrouter_throttle(exc)
            err = ProviderError(throttle["error"], model=model)
            err.http_status = 429
            err.throttle = throttle
            raise err from None
        if provider == "openrouter" or image_request:
            message = f"{RELAY_LABELS[provider]} request failed (HTTP {exc.code})."
            code = None
        else:
            message, code = _http_error_detail(provider, exc)
        err = ProviderError(message, model=model)
        err.code = code
        err.http_status = exc.code if 400 <= exc.code < 600 else 502  # type: ignore[attr-defined]
        raise err from None
    except (urllib.error.URLError, TimeoutError, OSError):
        err = ProviderError(f"{RELAY_LABELS.get(provider, provider)} is unavailable or timed out.", model=model)
        err.http_status = 504  # type: ignore[attr-defined]
        raise err from None
    except (ValueError, KeyError, IndexError, AttributeError, TypeError, http.client.HTTPException):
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


def _openrouter_allowance_number(value, *, count=False):
    # Reject coercions, infinities, NaN and out-of-range values; zero is data.
    if type(value) not in (int, float) or not 0 <= value <= 2**53 - 1:
        return None
    if count:
        return int(value) if int(value) == value else None
    return value


def openrouter_key_allowance(api_key):
    """Read an explicitly supplied key's published limits, not credits or a quota estimate."""
    if not isinstance(api_key, str) or not re.fullmatch(r"[!-~]{1,2048}", api_key):
        raise ValueError("Enter a valid OpenRouter API key.")
    result = {"state": "unavailable", "limit": None, "limit_remaining": None,
              "limit_reset": None, "free_model_daily_requests": None}
    try:
        # OpenRouter Get current API key: https://openrouter.ai/docs/api/api-reference/api-keys/get-current-api-key
        data = _openrouter_metadata("/key", api_key)["data"]
        if not isinstance(data, dict):
            return result
        if data.get("is_management_key") or data.get("is_provisioning_key"):
            return {**result, "state": "rejected"}
        reset = data.get("limit_reset")
        daily = data.get("free_model_daily_requests")
        return {
            "state": "available",
            "limit": _openrouter_allowance_number(data.get("limit")),
            "limit_remaining": _openrouter_allowance_number(data.get("limit_remaining")),
            "limit_reset": reset if reset in ("daily", "weekly", "monthly") else None,
            "free_model_daily_requests": (
                {name: _openrouter_allowance_number(daily.get(name), count=True) for name in ("limit", "remaining", "used")}
                if isinstance(daily, dict) else None
            ),
        }
    except urllib.error.HTTPError as exc:
        exc.close()
        return {**result, "state": "rejected"} if exc.code in (401, 403) else result
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return result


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


# Groq Chat Completions: https://console.groq.com/docs/api-reference
GROQ_EFFORT_MODELS = ("openai/gpt-oss-20b", "openai/gpt-oss-120b")
GROQ_EFFORTS = ("low", "medium", "high")


def _object_schema(properties):
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


_TEXT = {"type": "string"}
_ANSWER_SCHEMA = _object_schema({"answer": {**_TEXT, "minLength": 1}, "handoff": {**_TEXT, "minLength": 1}})
_ASSESS_SCHEMA = _object_schema({"passed": {"type": "boolean"}, "explanation": _TEXT,
                                 "issues": {"type": "array", "items": _TEXT, "maxItems": 8}})
_PLAN_SCHEMA = _object_schema({"steps": {"type": "array", "minItems": 1, "maxItems": 5,
    "items": _object_schema({
        "id": _TEXT, "title": _TEXT, "instruction": _TEXT,
        "depends_on": {"type": "array", "items": _TEXT},
        "criteria": {"type": "array", "items": _TEXT, "minItems": 1, "maxItems": 5},
        "effort": {"type": "string", "enum": ["low", "medium", "high"]},
        "skill": {"type": "string", "enum": ["extraction", "calculation", "coding", "writing", "analysis", "general"]},
    })}})
_OLLAMA_STAGE_CONTRACTS = {"solve": _ANSWER_SCHEMA, "synthesize": _ANSWER_SCHEMA,
                   "assess": _ASSESS_SCHEMA, "plan": _PLAN_SCHEMA}


IMAGE_MAX_BYTES = 2 * 1024 * 1024
GEMINI_IMAGE_MODELS = frozenset(("gemini-2.5-flash", "gemini-2.5-flash-lite"))


def _gemini_image_part(image: Any) -> dict[str, Any]:
    if not isinstance(image, dict) or set(image) != {"data", "mime_type"}:
        raise ValueError("Attach one valid PNG, JPEG or WebP image up to 2 MiB.")
    data, mime = image["data"], image["mime_type"]
    if not isinstance(data, str) or not data or len(data) > 4 * ((IMAGE_MAX_BYTES + 2) // 3):
        raise ValueError("Attach one valid PNG, JPEG or WebP image up to 2 MiB.")
    try:
        raw = base64.b64decode(data, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("Attach one valid PNG, JPEG or WebP image up to 2 MiB.") from None
    png = len(raw) >= 45 and raw.startswith(bytes.fromhex("89504e470d0a1a0a0000000d49484452")) and raw.endswith(bytes.fromhex("0000000049454e44ae426082"))
    jpeg = len(raw) >= 10 and raw.startswith(bytes.fromhex("ffd8ff")) and raw.endswith(bytes.fromhex("ffd9"))
    webp = (len(raw) >= 20 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
            and raw[12:16] in (b"VP8 ", b"VP8L", b"VP8X") and int.from_bytes(raw[4:8], "little") == len(raw) - 8)
    if (not raw or len(raw) > IMAGE_MAX_BYTES or base64.b64encode(raw).decode("ascii") != data
            or not (mime == "image/png" and png or mime == "image/jpeg" and jpeg or mime == "image/webp" and webp)):
        raise ValueError("Attach one valid PNG, JPEG or WebP image up to 2 MiB.")
    return {"inlineData": {"mimeType": mime, "data": data}}


def _magnitude_request(path, body=None, **options):
    engine = ram_engine.engine
    if engine and engine.process is not None:
        try:
            return engine.inventory() if path == "models" else engine.request("/v1/" + path, body, **options)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, http.client.HTTPException):
            raise ProviderError("Local engine unavailable. Restart it in Add models or try a smaller model.") from None
    # Fixed loopback only. Never use configured proxies, redirects or API keys.
    # Offline loopback connects can take seconds on Windows. Keep detection
    # short without imposing the same timeout on a model's cold start.
    connection = http.client.HTTPConnection("127.0.0.1", 10100, timeout=0.1)
    try:
        connection.connect()
        connection.sock.settimeout(180 if body else 1)
        connection.request("POST" if body else "GET", "/inference/v1/" + path,
                           json.dumps(body) if body else None, {"Content-Type": "application/json"})
        relay_cancel.track(connection)
        response = connection.getresponse()
        if response.status != 200:
            raise ProviderError(f"Magnitude returned HTTP {response.status}. Check the model in Magnitude.")
        if options.get("read_stream") and "text/event-stream" in response.getheader("Content-Type", ""):
            return options["read_stream"](response)
        raw = response.read(2_500_001)
        if len(raw) > 2_500_000:
            raise ProviderError("Magnitude response exceeded the size limit.")
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise ValueError()
        return result
    except (OSError, http.client.HTTPException, ValueError, RecursionError):
        raise ProviderError("Could not reach Magnitude. Run magnitude serve and refresh local models.") from None
    finally:
        connection.close()


def magnitude_models():
    """Accept the local GGUF namespaces only, never custom provider listings."""
    try:
        engine = ram_engine.engine
        if engine and engine.mapped:
            return engine.inventory()["data"]
        rows = _magnitude_request("models").get("data")
    except (ProviderError, OSError, ValueError):
        return []
    return magnitude_entries(rows)


def magnitude_entries(rows):
    if not isinstance(rows, list):
        return []
    models = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        model = row.get("id")
        if not isinstance(model, str) or not re.fullmatch(r"[a-zA-Z0-9._:/-]{1,120}", model):
            continue
        local = model.startswith("local:") and row.get("owned_by") in ("folder", "ollama", "magnitude")
        gguf = model.startswith("hf:") and model.lower().endswith(".gguf") and row.get("owned_by") in ("magnitude", "huggingface", "huggingface-cache")
        if model.startswith("local:ssd-") or model in models or not (local or gguf) or row.get("object") != "model":
            models[model] = None
            continue
        context = row.get("context_length")
        params = row.get("supported_parameters")
        reasoning = row.get("reasoning")
        models[model] = {
            "id": model, "name": str(row.get("name") or model)[:120],
            **{k: row[k] for k in ("ram", "vram", "loaded") if k in row},
            "context": context if type(context) is int and 512 <= context <= 2_000_000 else 4096,
            "json": isinstance(params, list) and "response_format" in params,
            "disable_reasoning": isinstance(reasoning, dict) and isinstance(reasoning.get("supported_efforts"), list)
                                 and "none" in reasoning["supported_efforts"],
        }
    return [item for item in models.values() if item]


def _gguf_stage(provider, model, prompt, limit, plain, *, engine=None, on_text=None):
    engine = engine or ram_engine.engine
    if provider == "ssd" and (not engine or not engine.mapped or engine.mapped.info["id"] != model):
        raise ProviderError("Reopen this GGUF in Add models.", model=model)
    inventory = engine.inventory()["data"] if provider == "ssd" else magnitude_models()
    entry = next((item for item in inventory if item["id"] == model
                  and item.get("provider", "magnitude") == provider), None)
    if not entry:
        raise ProviderError("Local model unavailable. Open Add models to check the engine and free RAM.", model=model)
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "stream": False, "max_tokens": limit, "temperature": 0}
    options = {}
    if on_text:
        body.update(stream=True, stream_options={"include_usage": True})
        options["read_stream"] = lambda response: _stream_reply(response, on_text)
    if entry["disable_reasoning"]:
        body["reasoning_effort"] = "none"
    if not plain and entry["json"]:
        body["response_format"] = {"type": "json_object"}
    if provider == "ssd":
        # Match Workbench's conservative context estimate. Pi can add long
        # tool guides after admission, so retain its existing short reply allowance.
        remaining = entry["context"] - len(prompt.encode("utf-8")) - 384
        body.update(max_tokens=min(limit, max(512, remaining)), cache_prompt=False)
        try:
            result = engine.request("/v1/chat/completions", body, **options)
        except (OSError, ValueError, http.client.HTTPException):
            if not engine.mapped:
                raise ProviderError("SSD engine stopped.", model=model) from None
            raise ProviderError("SSD inference failed. Shorten the prompt or reload the GGUF.", model=model) from None
    else:
        result = _magnitude_request("chat/completions", body, **options)
    try:
        choice = result["choices"][0]
        text = choice["message"]["content"]
        if result["model"] != model or not isinstance(text, str):
            raise ValueError()
        usage = result.get("usage") or {}
        return {"model": model, "auth_source": "local",
                "text": text.strip() if plain else _strip_json_fence(text),
                "input_tokens": usage.get("prompt_tokens"), "output_tokens": usage.get("completion_tokens"),
                "stop_reason": "output-limit" if choice.get("finish_reason") == "length" else None}
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        raise ProviderError("Unexpected local model or response.", model=model) from None


def relay_stage(
    provider: str,
    model: str,
    prompt: str,
    max_output_tokens: int,
    stage: str = "solve",
    api_key: str | None = None,
    strict_zero_cost: bool = False,
    expected_local_digest: str | None = None,
    *, reasoning_effort: str | None = None, quick_greeting: bool = False,
    progress: Callable[[str], None] | None = None,
    on_text: Callable[[str], None] | None = None,
    local_context: int | None = None,
    image: Any = None,
    desktop_frame: str | None = None,
    desktop_cloud_consent: bool = False,
    gguf_engine=None,
) -> dict[str, Any]:
    """Execute one workbench stage against a local or cloud provider."""
    provider = provider.strip()
    model = model.strip()
    plain_reply = stage == "reply"
    clean_text = str.strip if plain_reply else _strip_json_fence
    image_part = None
    if desktop_frame is not None:
        if stage != "solve" or image is not None or quick_greeting:
            raise ValueError("Window frames are only supported during a desktop check.")
        if provider == "ollama":
            if (not progress or desktop_cloud_consent or not re.fullmatch(r"(?:qwen(?:2\.5|3)-vl|llava|llama3\.2-vision|gemma3)(?::[a-z0-9._-]+)?", model, re.I)
                    or "cloud" in model.lower() or model.lower().startswith("gemma3:1b")):
                raise ValueError("Window frames require a local Ollama vision model.")
        elif provider not in RELAY_ENV_KEYS or desktop_cloud_consent is not True or model in ("auto", "openrouter/auto", "openrouter/free"):
            raise ValueError("Confirm sharing with a named cloud vision model first.")
        image_part = _gemini_image_part({"data": desktop_frame, "mime_type": "image/jpeg"})
    if image is not None:
        if strict_zero_cost or provider != "gemini" or model not in GEMINI_IMAGE_MODELS or stage != "solve":
            raise ValueError("Images require one selected Gemini 2.5 Flash or Flash-Lite model. No fallback was used.")
        image_part = _gemini_image_part(image)
    alias = provider == "openrouter" and len(model) <= 120 and re.fullmatch(
        r"~[a-zA-Z0-9._-]+/[a-zA-Z0-9._:-]+", model
    )
    if not alias and not re.fullmatch(r"[a-zA-Z0-9._:/-]{1,120}", model):
        raise ValueError("Enter a valid model identifier.")
    if not prompt or len(prompt) > 50000:
        raise ValueError("Prompt must be between 1 and 50,000 characters.")
    limit = max(32, min(4096, int(max_output_tokens)))
    guarded = provider == "openrouter" and strict_zero_cost or openrouter_free_route(provider, model)
    if strict_zero_cost and provider not in ("openrouter", "ollama", "magnitude", "ssd"):
        raise ValueError(ZERO_COST_ERROR)

    if reasoning_effort is not None and (
        provider != "groq" or model not in GROQ_EFFORT_MODELS or reasoning_effort not in GROQ_EFFORTS
    ):
        raise ValueError("Set reasoning effort only for Groq GPT-OSS 20B or 120B (low, medium, high).")
    if local_context is not None and (provider != "ollama" or type(local_context) is not int or not 1024 <= local_context <= 32768):
        raise ValueError("Local context must be between 1,024 and 32,768 tokens for Ollama.")
    if quick_greeting and (provider != "ollama" or stage != "solve"
                           or not re.fullmatch(r"(hi|hello|hey)[.!?]*", prompt, re.IGNORECASE)):
        raise ValueError("Quick greetings require a local Ollama solve request.")
    if expected_local_digest is not None and provider != "ollama":
        raise ValueError("Expected a verified local Ollama digest.")
    if provider in ("magnitude", "ssd"):
        if api_key:
            raise ValueError("Local engines do not accept API keys.")
        return _gguf_stage(provider, model, prompt, limit, plain_reply, engine=gguf_engine, on_text=on_text)
    if provider == "ollama":
        resolved = model if model != "auto" else (settings()["local_model"] or discover_local_model())
        if not resolved:
            err = ProviderError("No local Ollama model is installed or configured.", model=None)
            err.http_status = 400  # type: ignore[attr-defined]
            raise err
        body: dict[str, Any] = {
            "model": resolved,
            "stream": bool(on_text and progress),
            "messages": [{"role": "user", "content": prompt}],
            "options": {"num_predict": limit, "temperature": 0},
        }
        if desktop_frame is not None:
            body["messages"][0]["images"] = [desktop_frame]
        if not plain_reply:
            body["format"] = "json"
        if os.environ.get("RELAY_OLLAMA_CPU") == "1":
            body["options"].update(num_gpu=0, num_ctx=4096)
        if local_context is not None:
            body["options"]["num_ctx"] = local_context
        timeout = 420 if os.environ.get("RELAY_OLLAMA_CPU") == "1" else 90
        controlled_thinking = (
            re.match(r"^qwen3(?:[.:-]|$)", resolved.lower())
            or re.fullmatch(r"deepseek-r1(?::[a-z0-9._-]+)?", resolved.lower())
        ) and (plain_reply or stage in _OLLAMA_STAGE_CONTRACTS)
        if quick_greeting:
            timeout = 30
            body["options"].update(num_predict=min(limit, 96), num_ctx=min(local_context or 2048, 2048))
            body["format"] = _ANSWER_SCHEMA
            body["messages"].insert(0, {
                "role": "system",
                "content": ('You are HALO. Respond warmly to the greeting in one short sentence that offers help. '
                            'Return JSON only. Example: {"answer":"Hi! What can I help you with?",'
                            '"handoff":"Greeted the user."}'),
            })
        elif stage in _OLLAMA_STAGE_CONTRACTS and (
            controlled_thinking or re.fullmatch(r"qwen2\.5(?::[a-z0-9._-]+)?", resolved.lower())
        ):
            # JSON mode alone lets Qwen 2.5 return numeric answers instead of stage strings.
            body["format"] = _OLLAMA_STAGE_CONTRACTS[stage]
            body["messages"].insert(0, {
                "role": "system",
                "content": "You are HALO, an AI assistant. Follow the current task and return the requested JSON fields only.",
            })
        if controlled_thinking:
            body["think"] = False
            # Ollama's Qwen3-VL thinking renderer can consume the entire JSON
            # budget even with think=false. Start its structured reply directly.
            if stage == "solve" and re.fullmatch(r"qwen3-vl(?::[a-z0-9._-]+)?", resolved, re.I):
                body["messages"].append({"role": "assistant", "content": "<think>\n\n</think>\n\n"})
        before = _ollama_tags().get(resolved) if expected_local_digest else None
        started = time.monotonic()
        if progress is not None:
            payload = _local_ollama_with_progress(body, resolved, timeout, progress, on_text=on_text)
        else:
            payload = _relay_request("ollama", OLLAMA_URL, {"Content-Type": "application/json"}, body, resolved, timeout)
        inference_ms = round((time.monotonic() - started) * 1000)
        text = payload.get("message", {}).get("content", "")
        result = {
            "text": clean_text(text if isinstance(text, str) else ""),
            "input_tokens": payload.get("prompt_eval_count"),
            "output_tokens": payload.get("eval_count"),
            "model": payload.get("model", resolved),
            "auth_source": "local",
        }
        if payload.get("done_reason") == "length":
            result["stop_reason"] = "output-limit"
        if before and before == expected_local_digest and payload.get("model") == resolved:
            if _ollama_tags().get(resolved) == before:
                result["model_version"] = before
                result["verified_inference_ms"] = inference_ms
        return result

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

    stream_options = {"on_text": on_text} if on_text else {}
    system_prompt = ("Answer directly in text or Markdown." if plain_reply
                     else "Return only a single valid JSON object with no markdown fences or extra text.")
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
                "messages": [{"role": "user", "content": prompt if not desktop_frame else [
                    {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": desktop_frame}},
                    {"type": "text", "text": prompt}]}],
            },
            model, **stream_options,
        )
        parts = payload.get("content") or []
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict) and p.get("type") == "text")
        usage = payload.get("usage") or {}
        return {
            "text": clean_text(text),
            "input_tokens": usage.get("input_tokens"),
            "output_tokens": usage.get("output_tokens"),
            "model": payload.get("model", model),
            "auth_source": "byok" if user_key else "server",
            **({"stop_reason": "output-limit"} if payload.get("stop_reason") == "max_tokens" else {}),
        }

    if provider == "gemini":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(model, safe='')}:generateContent"
        generation_config = {"maxOutputTokens": limit, "responseMimeType": "text/plain" if plain_reply else "application/json"}
        if model != "gemini-3.5-flash-lite":
            generation_config["temperature"] = 0
        payload = _relay_request(
            provider,
            url,
            {"Content-Type": "application/json", "x-goog-api-key": key},
            {
                "contents": [{"role": "user", "parts": [{"text": prompt}] + ([image_part] if image_part else [])}],
                "generationConfig": generation_config,
            },
            model, **stream_options,
        )
        candidates = payload.get("candidates") or []
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict) and not p.get("thought"))
        usage = payload.get("usageMetadata") or {}
        candidates_tokens = usage.get("candidatesTokenCount")
        thinking_tokens = usage.get("thoughtsTokenCount", 0)
        return {
            "text": clean_text(text),
            "input_tokens": usage.get("promptTokenCount"),
            "output_tokens": candidates_tokens + thinking_tokens
            if type(candidates_tokens) is int and candidates_tokens >= 0
            and type(thinking_tokens) is int and thinking_tokens >= 0 else None,
            "model": payload.get("modelVersion", model),
            "auth_source": "byok" if user_key else "server",
            **({"stop_reason": "output-limit"} if candidates and candidates[0].get("finishReason") == "MAX_TOKENS" else {}),
        }

    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
    compat_body: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
    }
    if desktop_frame:
        compat_body["messages"][-1]["content"] = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + desktop_frame}},
        ]
        if provider == "openrouter":
            compat_body["provider"] = {"allow_fallbacks": False}
    if provider == "openai":
        compat_body["max_completion_tokens"] = limit
        if not plain_reply:
            compat_body["response_format"] = {"type": "json_object"}
    elif provider == "groq":
        compat_body["max_tokens"] = limit
        compat_body["temperature"] = 0
        if not plain_reply:
            compat_body["response_format"] = {"type": "json_object"}
        if reasoning_effort is not None:
            compat_body["reasoning_effort"] = reasoning_effort
    else:
        headers["HTTP-Referer"] = "https://relay-adaptive-runtime.vercel.app"
        headers["X-Title"] = "Relay Adaptive Runtime"
        compat_body["max_tokens"] = limit
        compat_body["temperature"] = 0

    if (provider == "openrouter" and model == "openrouter/free") and not plain_reply:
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
        payload = _relay_request(provider, OPENAI_COMPAT_URLS[provider], headers, compat_body, model, **stream_options)
    except ProviderError as exc:
        if guarded and not getattr(exc, "throttle", None):
            exc.args = (f"{exc} Free cloud could not complete this request. Try another verified free model or a local model.",)
        raise
    choices = payload.get("choices") or []
    content = choices[0].get("message", {}).get("content", "") if choices else ""
    usage = payload.get("usage") or {}
    return {
        "text": clean_text(content if isinstance(content, str) else ""),
        "input_tokens": usage.get("prompt_tokens"),
        "output_tokens": usage.get("completion_tokens"),
        "model": payload.get("model", model),
        "auth_source": "byok" if user_key else "server",
        **({"stop_reason": "output-limit"} if choices and choices[0].get("finish_reason") == "length" else {}),
    }
