import io
import json
import tempfile
import threading
import unittest
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import app
import providers


@contextmanager
def serving(server):
    with server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


class RelayProgressTests(unittest.TestCase):
    def test_real_network_phases_and_response_are_separate(self):
        release = threading.Event()

        class Ollama(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                release.wait(4)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"message":{"content":"hello"},"done_reason":"length","eval_count":9}')

        with tempfile.TemporaryDirectory() as tmp, patch.object(app, "DATA", Path(tmp)), patch.object(app, "discover_local_model"), \
                serving(ThreadingHTTPServer(("127.0.0.1", 0), Ollama)) as upstream, \
                patch.object(providers, "OLLAMA_URL", f"http://127.0.0.1:{upstream}/api/chat"), \
                serving(app.create_server(0)) as port:
            request = urllib.request.Request(f"http://127.0.0.1:{port}/api/relay",
                data=json.dumps({"provider":"ollama","model":"qwen3:4b","prompt":"fixture","stage":"solve",
                                 "strict_zero_cost":True}).encode(),
                headers={"Content-Type":"application/json","Accept":"application/x-ndjson"})
            try:
                with urllib.request.urlopen(request, timeout=6) as response:
                    self.assertEqual(response.headers.get_content_type(), "application/x-ndjson")
                    phases = [json.loads(response.readline())["phase"] for _ in range(5)]
                    self.assertEqual(phases, ["accepted","connecting","connected","sending","waiting"])
                    release.set()
                    self.assertEqual(json.loads(response.readline())["phase"], "receiving")
                    result = json.loads(response.readline())["result"]
                    self.assertEqual(result["text"], "hello")
                    self.assertEqual(result["stop_reason"], "output-limit")
                    self.assertEqual(result["output_tokens"], 9)
            finally:
                release.set()

    def test_reply_reaches_client_before_completion(self):
        release = threading.Event()

        class Ollama(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if not body["stream"]:
                    self.send_error(400)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson")
                self.end_headers()
                self.wfile.write(b'{"message":{"thinking":"hidden","content":"Hi"}}\n')
                self.wfile.flush()
                if release.wait(5):
                    self.wfile.write(b'{"message":{"content":"!"},"done":true,"eval_count":2}\n')

        with tempfile.TemporaryDirectory() as tmp, patch.object(app, "DATA", Path(tmp)), \
                serving(ThreadingHTTPServer(("127.0.0.1", 0), Ollama)) as upstream, \
                patch.object(providers, "OLLAMA_URL", f"http://127.0.0.1:{upstream}/api/chat"), \
                serving(app.create_server(0)) as port:
            request = urllib.request.Request(f"http://127.0.0.1:{port}/api/relay",
                data=json.dumps(dict(provider="ollama", model="test", prompt="fixture", stage="reply")).encode(),
                headers={"Content-Type":"application/json","Accept":"application/x-ndjson","X-HALO-Stream":"1"})
            try:
                with urllib.request.urlopen(request, timeout=7) as response:
                    events = (json.loads(line) for line in response)
                    self.assertEqual(next(item for item in events if "phase" not in item), {"delta":"Hi"})
                    release.set()
                    self.assertEqual(next(events), {"delta":"!"})
                    result = next(events)["result"]
                    self.assertEqual((result["text"], result["output_tokens"]), ("Hi!", 2))
            finally:
                release.set()

    def test_gguf_stream_usage_and_reasoning(self):
        data = io.BytesIO(
            b'data: {"model":"local","choices":[{"delta":{"reasoning_content":"private"}}]}\n\n'
            b'data: {"choices":[{"delta":{"content":"answer"},"finish_reason":"length"}]}\n\n'
            b'data: {"choices":[],"usage":{"completion_tokens":7}}\n\ndata: [DONE]\n\n')
        parts = []
        result = providers._stream_reply(data, parts.append)
        self.assertEqual(parts, ["answer"])
        self.assertEqual(result["choices"][0]["finish_reason"], "length")
        self.assertEqual(result["usage"]["completion_tokens"], 7)

    def test_truncated_stream_is_not_a_finished_reply(self):
        for ollama, data in [(True, b'{"message":{"content":"unfinished"}}\n'),
                             (False, b'data: {"choices":[{"delta":{"content":"unfinished"}}]}\n\n')]:
            with self.assertRaises(ValueError):
                providers._stream_reply(io.BytesIO(data), lambda _: None, ollama=ollama)

    def test_cloud_stream_filters_thoughts_and_keeps_usage(self):
        events = [
            {"candidates":[{"content":{"parts":[{"text":"secret","thought":True},{"text":"Hello"}]}}]},
            {"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"!"}]}}],
             "usageMetadata":{"candidatesTokenCount":2}},
        ]
        data = io.BytesIO(b"".join(b"data: "+json.dumps(e).encode()+b"\r\n\r\n" for e in events))
        parts = []
        result = providers._stream_reply(data, parts.append, provider="gemini", requested="fixture")
        self.assertEqual(parts, ["Hello","!"])
        self.assertEqual(result["usageMetadata"]["candidatesTokenCount"], 2)
        self.assertEqual(result["candidates"][0]["content"]["parts"], [{"text":"Hello!"}])

    def test_cloud_stream_rejects_incomplete_result(self):
        for provider in ("gemini", "anthropic", "openrouter"):
            with self.assertRaises(ValueError):
                providers._stream_reply(io.BytesIO(b'data: {}\n\n'), lambda _:None, provider=provider)

    def test_stop_only_interrupts_matching_generation_and_frees_relay(self):
        closed = threading.Event()
        identifier = "a" * 36

        class Ollama(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson")
                self.end_headers()
                self.wfile.write(b'{"message":{"content":"start"}}\n')
                self.wfile.flush()
                self.connection.settimeout(6)
                if not self.rfile.read(1):
                    closed.set()

        with tempfile.TemporaryDirectory() as tmp, patch.object(app, "DATA", Path(tmp)), \
                patch.object(app, "discover_local_model"), \
                serving(ThreadingHTTPServer(("127.0.0.1", 0), Ollama)) as upstream, \
                patch.object(providers, "OLLAMA_URL", f"http://127.0.0.1:{upstream}/api/chat"), \
                serving(app.create_server(0)) as port:
            base = f"http://127.0.0.1:{port}/api/relay"

            def stop(key):
                req = urllib.request.Request(base+"/stop", method="POST", headers={"X-HALO-Generation":key})
                with urllib.request.urlopen(req, timeout=3) as response:
                    return json.load(response)["stopped"]

            req = urllib.request.Request(base,
                data=json.dumps(dict(provider="ollama", model="test", prompt="fixture", stage="reply")).encode(),
                headers={"Content-Type":"application/json","Accept":"application/x-ndjson",
                         "X-HALO-Stream":"1","X-HALO-Generation":identifier})
            with urllib.request.urlopen(req, timeout=5) as response:
                events = (json.loads(line) for line in response)
                self.assertEqual(next(item for item in events if "delta" in item), {"delta":"start"})
                self.assertFalse(stop("b"*36))
                self.assertFalse(closed.is_set())
                self.assertTrue(stop(identifier))
                self.assertTrue(closed.wait(2))
                self.assertFalse(any("result" in item for item in events))
            self.assertFalse(stop(identifier))
            self.assertFalse(app.RUN_LOCK.locked())
