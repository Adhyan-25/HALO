"""Relay local workbench. Start with python app.py."""
import argparse
import json
import math
import logging
import os
import socket
import sqlite3
import threading
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from providers import (
    ProviderError, discover_local_model, openrouter_free_route, openrouter_key_status,
    relay_stage, server_providers, settings,
)
from credential_store import CredentialStore, CredentialStoreUnavailable
import local_models
from runtime import run_workflow


WEB = Path(__file__).resolve().parent / "web"
DATA = Path(os.environ.get("RELAY_DATA_DIR", Path.home() / ".relay-workbench"))
RUN_LOCK = threading.Lock()
CREDENTIAL_STORE = CredentialStore()
ASSETS = {"/": ("index.html", "text/html"), "/workbench": ("workbench.html", "text/html"),
          "/why-halo": ("why-halo.html", "text/html"), "/why-halo/": ("why-halo.html", "text/html"),
          "/why-halo.html": ("why-halo.html", "text/html"),
          "/why-halo.css": ("why-halo.css", "text/css"),
          "/why-halo.js": ("why-halo.js", "text/javascript"),
          "/theme-init.js": ("theme-init.js", "text/javascript"),
          "/account": ("account.html", "text/html"),
          "/account.js": ("account.js", "text/javascript"),
          "/account.css": ("account.css", "text/css"),
          "/admin": ("admin.html", "text/html"), "/admin/": ("admin.html", "text/html"),
          "/admin.html": ("admin.html", "text/html"),
          "/admin.js": ("admin.js", "text/javascript"), "/admin.css": ("admin.css", "text/css"),
          "/model-catalogue.js": ("model-catalogue.js", "text/javascript"),
          "/general-workflow.js": ("general-workflow.js", "text/javascript"),
          "/task-routing-ui.js": ("task-routing-ui.js", "text/javascript"),
          "/provider-key-store.js": ("provider-key-store.js", "text/javascript"),
          "/task-routing.css": ("task-routing.css", "text/css"),
          "/composer.css": ("composer.css", "text/css"),
          "/halo-loading-performance.css": ("halo-loading-performance.css", "text/css"),
          "/app.js": ("app.js", "text/javascript"), "/home.js": ("home.js", "text/javascript"),
          "/home.css": ("home.css", "text/css"), "/style.css": ("style.css", "text/css"),
          "/guide": ("guide.html", "text/html"), "/guide/": ("guide.html", "text/html"),
          "/guide.html": ("guide.html", "text/html"), "/guide.css": ("guide.css", "text/css"),
          "/guide.js": ("guide.js", "text/javascript"),
          "/cloud-usage.js": ("cloud-usage.js", "text/javascript"),
          "/desktop-updates.js": ("desktop-updates.js", "text/javascript"),
          "/link-previews.js": ("link-previews.js", "text/javascript"),
          "/link-previews.css": ("link-previews.css", "text/css"),
          "/halo-logo.svg": ("halo-logo.svg", "image/svg+xml"),
          "/halo-wordmark.svg": ("halo-wordmark.svg", "image/svg+xml"),
          "/halo-favicon.svg": ("halo-favicon.svg", "image/svg+xml"),
          "/halo-brand.css": ("halo-brand.css", "text/css"),
          "/dark-theme.css": ("dark-theme.css", "text/css"),
          "/theme.js": ("theme.js", "text/javascript"),
          "/halo-loader.js": ("halo-loader.js", "text/javascript")}
ASSETS["/halo-loading-performance.css"] = ("halo-loading-performance.css", "text/css")
ASSETS["/minimal.css"] = ("minimal.css", "text/css")
ASSETS["/halo-orbit.js"] = ("halo-orbit.js", "text/javascript")


def database():
    return sqlite3.connect(DATA / "runs.sqlite3", timeout=8)


def recent(limit=40):
    with database() as db:
        rows = db.execute("SELECT payload FROM runs ORDER BY seq DESC LIMIT ?", (limit,))
        return [json.loads(row[0]) for row in rows]


def resource_metrics(run):
    """Price reported live usage only when the operator supplied both rates."""
    steps = run["steps"]
    cloud = [s for s in steps if s["tier"] == "cloud" and s["status"] != "skipped"]
    cost = None
    if run["mode"] == "live":
        if not cloud:
            cost = 0
        else:
            try:
                rates = {key: float(os.environ[env]) for key, env in (
                    ("input_tokens", "RELAY_INPUT_USD_PER_MILLION"),
                    ("output_tokens", "RELAY_OUTPUT_USD_PER_MILLION"))}
                if all(math.isfinite(price) and price >= 0 for price in rates.values()):
                    estimate = sum(s[k] * price / 1e6 for s in cloud for k, price in rates.items())
                    cost = estimate if math.isfinite(estimate) else None
            except (KeyError, ValueError, TypeError, OverflowError):
                pass
    return {
        "cloud_cost_usd": cost,
        "local_inference_ms": round(sum(s["latency_ms"] for s in steps if s["tier"] == "local"), 1),
        "validation_rejections": sum(s["status"] == "rejected" for s in steps),
    }


def inputs(body):
    if not isinstance(body, dict):
        raise ValueError("Expected a JSON object.")
    if body.get("workflow", "brief") != "brief":
        raise ValueError("Direct /api/run and /api/compare support cited briefs only. Use the Workbench for general tasks; desktop and hosted Workbench share the same task engine.")
    values = {}
    for key, limit in (("goal", 500), ("notes", 12000)):
        value = body.get(key)
        if not isinstance(value, str) or not 0 < len(value.strip()) <= limit:
            raise ValueError(f"Enter {key} between 1 and {limit} characters.")
        values[key] = value.strip()
    for key, allowed in (("policy", ("adaptive", "local", "strong")), ("mode", ("demo", "live"))):
        value = body.get(key, allowed[0])
        if value not in allowed:
            raise ValueError(f"Choose a supported {key}.")
        values[key] = value
    if body.get("strict_zero_cost", False) is not False and values["mode"] == "live":
        raise ValueError("Use the Workbench for Strict Zero Cost. This legacy live route can call paid models.")
    budget = body.get("budget", 5000)
    if type(budget) is not int or not 0 <= budget <= 100000:
        raise ValueError("Enter a whole cloud token budget between 0 and 100000.")
    return dict(values, budget=budget)


def hosted_account_url():
    """The desktop opens the owner-configured account page in the system browser."""
    try:
        origin = urlsplit(os.environ.get("HALO_ACCOUNT_ORIGIN", "").strip())
        if (origin.scheme == "https" and origin.hostname and origin.username is None
                and origin.password is None and origin.path in ("", "/")
                and not origin.query and not origin.fragment
                and not any(c.isspace() or c in "\\@" for c in origin.netloc)):
            return f"https://{origin.netloc}/account"
    except ValueError:
        pass
    return None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        logging.getLogger("relay.http").debug(format, *args)

    def respond(self, code, payload, mime="application/json"):
        data = payload if isinstance(payload, bytes) else json.dumps(payload, allow_nan=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if self.path == "/account":
            self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self' https://openrouter.ai/api/v1/models; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)

    def local_request(self):
        port = self.server.server_port
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        if host in (f"127.0.0.1:{port}", f"localhost:{port}") and origin in (None, "http://" + host):
            return True
        self.respond(403, {"error": "Open Relay from its local address."})
        return False

    def do_GET(self):
        if not self.local_request():
            return
        if self.path == "/api/account":
            self.respond(200, {"state": "external" if hosted_account_url() else "unavailable"})
        elif self.path == "/api/admin":
            self.respond(503, {"state": "unavailable", "error": "Admin tools are available only on the authenticated HALO website."})
        elif self.path == "/api/provider-credentials":
            try:
                self.respond(200, {"available": True, "keys": CREDENTIAL_STORE.list()})
            except CredentialStoreUnavailable:
                self.respond(503, {"available": False, "keys": {}})
        elif self.path == "/api/state":
            self.respond(200, {"runs": recent(), "settings": settings()})
        elif self.path == "/api/models":
            discover_local_model()
            self.respond(200, {"local_model": settings()["local_model"], "local_models": settings()["local_models"]})
        elif self.path == "/api/updates" and getattr(self.server, "updater", None):
            self.respond(200, self.server.updater.snapshot())
        elif self.path == "/api/relay":
            self.respond(200, {
                "runtime": "local",
                "desktop": bool(getattr(self.server, "desktop", False)),
                "server_providers": server_providers(),
                "local_model": settings()["local_model"],
                "local_models": settings()["local_models"],
            })
        elif self.path == "/api/local-models":
            self.respond(200, local_models.overview())
        elif self.path in ASSETS:
            filename, mime = ASSETS[self.path]
            self.respond(200, (WEB / filename).read_bytes(), mime)
        else:
            self.respond(404, {"error": "Unknown route."})

    def _read_json(self, limit=150000):
        length = int(self.headers.get("Content-Length", "0"))
        if self.headers.get_content_type() != "application/json" or not 0 < length <= limit:
            raise ValueError("Send a JSON request body.")
        return json.loads(self.rfile.read(length))

    def do_POST(self):
        if not self.local_request():
            return
        if self.path == "/api/account":
            if self.headers.get("Origin") != "http://" + self.headers.get("Host", ""):
                return self.respond(403, {"error": "Open the account page from HALO."})
            url = hosted_account_url()
            if not url:
                return self.respond(503, {"error": "HALO accounts are unavailable here. You can continue as a guest."})
            try:
                if self._read_json(256) != {"action": "open"}:
                    raise ValueError()
            except (ValueError, UnicodeError):
                return self.respond(400, {"error": "Invalid account request."})
            try:
                opened = webbrowser.open(url, new=2)
            except (OSError, webbrowser.Error):
                opened = False
            if not opened:
                return self.respond(503, {"error": "Could not open your web browser."})
            return self.respond(200, {"message": "Continue in your web browser."})
        if self.path in ("/api/provider-credentials", "/api/provider-credentials/delete"):
            try:
                body = self._read_json(4096)
                if not isinstance(body, dict):
                    raise ValueError("Expected a JSON object.")
                if self.path.endswith("/delete"):
                    if set(body) != {"provider"}:
                        raise ValueError("Invalid credential request.")
                    CREDENTIAL_STORE.delete(body["provider"])
                    return self.respond(200, {"removed": True})
                if set(body) != {"provider", "api_key"}:
                    raise ValueError("Invalid credential request.")
                CREDENTIAL_STORE.set(body["provider"], body["api_key"])
                return self.respond(200, {"saved": True})
            except CredentialStoreUnavailable:
                return self.respond(503, {"error": "Windows Credential Manager is unavailable. The key stays in this tab only."})
            except (ValueError, TypeError, UnicodeError) as exc:
                return self.respond(400, {"error": str(exc)})
        if self.path in ("/api/updates/check", "/api/updates/install"):
            updater = getattr(self.server, "updater", None)
            if updater is None:
                return self.respond(404, {"error": "Updates are available in HALO Desktop."})
            try:
                if not isinstance(self._read_json(1024), dict):
                    raise ValueError("Expected a JSON object.")
                if self.path.endswith("/install") and RUN_LOCK.locked():
                    return self.respond(409, {"error": "Wait for the current task to finish before updating."})
                return self.respond(200, updater.install() if self.path.endswith("/install") else updater.check())
            except (ValueError, TypeError, UnicodeError) as exc:
                return self.respond(400, {"error": str(exc)})
        if self.path == "/api/relay":
            updater = getattr(self.server, "updater", None)
            if updater and updater.snapshot()["state"] in ("downloading", "installing"):
                return self.respond(409, {"error": "HALO is updating. Start a new task after it restarts."})
            try:
                body = self._read_json(200000)
                if not isinstance(body, dict):
                    raise ValueError("Expected a JSON object.")
                if body.get("action") == "validate_openrouter_key":
                    return self.respond(200, openrouter_key_status(body.get("api_key")))
                strict = body.get("strict_zero_cost", False)
                if not isinstance(strict, bool):
                    raise ValueError("Strict Zero Cost must be a boolean.")
                provider = str(body.get("provider", "")).strip()
                model = str(body.get("model", "")).strip()
                if strict or openrouter_free_route(provider, model):
                    fields = {"provider", "model", "prompt", "max_output_tokens", "stage", "api_key", "strict_zero_cost"}
                    if body.keys() - fields:
                        raise ValueError("Strict Zero Cost accepts only a single text model and no add-ons or fallbacks.")
                result = relay_stage(
                    provider,
                    model,
                    str(body.get("prompt", "")),
                    int(body.get("max_output_tokens", 1200)),
                    str(body.get("stage", "extract")),
                    body.get("api_key"),
                    strict,
                )
                return self.respond(200, result)
            except ProviderError as exc:
                status = getattr(exc, "http_status", 502)
                return self.respond(status, {"error": str(exc)})
            except (ValueError, TypeError, UnicodeError) as exc:
                return self.respond(400, {"error": str(exc)})
        if self.path == "/api/local-models/pull":
            try:
                body = self._read_json(1024)
                return self.respond(200, local_models.PULLS.start(str(body.get("model", "")) if isinstance(body, dict) else ""))
            except (ValueError, UnicodeError) as exc:
                return self.respond(400, {"error": str(exc)})
        if self.path == "/api/record":
            try:
                run = self._read_json(3000000)
                if not isinstance(run, dict) or not isinstance(run.get("id"), str):
                    raise ValueError("Expected a run payload.")
                with database() as db:
                    db.execute("INSERT INTO runs(payload) VALUES (?)", (json.dumps(run),))
                return self.respond(200, {"ok": True})
            except (ValueError, UnicodeError) as exc:
                return self.respond(400, {"error": str(exc)})
        if self.path not in ("/api/run", "/api/compare"):
            return self.respond(404, {"error": "Unknown route."})
        updater = getattr(self.server, "updater", None)
        if updater and updater.snapshot()["state"] in ("downloading", "installing"):
            return self.respond(409, {"error": "HALO is updating. Start a new task after it restarts."})
        try:
            values = inputs(self._read_json())
        except (ValueError, UnicodeError) as exc:
            return self.respond(400, {"error": str(exc)})
        if not RUN_LOCK.acquire(blocking=False):
            return self.respond(409, {"error": "A workflow is running. Try again after it finishes."})
        try:
            history = recent(100)
            comparison = self.path == "/api/compare"
            policies = ["adaptive", "local", "strong"] if comparison else [values["policy"]]
            runs = []
            for policy in policies:
                values["policy"] = policy
                run = run_workflow(**values, history=history)
                run["metrics"].update(resource_metrics(run))
                run["created_at"] = datetime.now(timezone.utc).isoformat()
                runs.append(run)
                with database() as db:
                    db.execute("INSERT INTO runs(payload) VALUES (?)", (json.dumps(run),))
            self.respond(200, {"runs": runs} if comparison else runs[0])
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            logging.exception("The runtime could not finish")
            self.respond(500, {"error": "The runtime could not finish. Check the Relay log for details."})
        finally:
            RUN_LOCK.release()


class LocalHTTPServer(ThreadingHTTPServer):
    # Windows SO_REUSEADDR permits two apps to bind the same address, producing
    # unpredictable replies instead of a useful "port in use" startup error.
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def create_server(port=8765):
    """Initialize persistent data and bind Relay to this computer."""
    discover_local_model()
    DATA.mkdir(parents=True, exist_ok=True)
    with database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS runs(seq INTEGER PRIMARY KEY, payload TEXT NOT NULL)")
    return LocalHTTPServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description="Start the Relay workbench")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--cpu", action="store_true", help="Ask Ollama to use CPU inference")
    args = parser.parse_args()
    if args.cpu:
        os.environ["RELAY_OLLAMA_CPU"] = "1"
    with create_server(args.port) as server:
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"Relay is running at {url}. Press Ctrl+C to stop.", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
