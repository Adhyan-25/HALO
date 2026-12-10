import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

import app
import providers


class QuickOllamaGreetingTests(unittest.TestCase):
    def test_strict_local_greeting_reaches_ollama_without_allowing_cloud(self):
        fake_reply = {"message": {"content": '{"answer":"Hello!","handoff":"Greeting"}'}}
        with tempfile.TemporaryDirectory() as storage, patch.object(app, "DATA", Path(storage)), \
                patch.object(app, "discover_local_model"), patch.object(providers, "_relay_request", return_value=fake_reply) as send:
            with app.create_server(0) as server:
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                origin = f"http://127.0.0.1:{server.server_port}"

                def post(**updates):
                    payload = {"provider": "ollama", "model": "qwen3:4b", "prompt": "hi",
                               "stage": "solve", "max_output_tokens": 96, "quick_greeting": True,
                               "strict_zero_cost": True}
                    request = urllib.request.Request(origin + "/api/relay", data=json.dumps(payload | updates).encode(),
                                                     headers={"Content-Type": "application/json", "Origin": origin})
                    return urllib.request.urlopen(request, timeout=5)

                try:
                    for invalid in ({"provider": "openrouter"}, {"stage": "plan"}, {"quick_greeting": "yes"}, {"prompt": "hi and summarize this"}):
                        with self.assertRaises(urllib.error.HTTPError) as error:
                            post(**invalid)
                        self.assertEqual(error.exception.code, 400)
                        error.exception.close()
                    send.assert_not_called()
                    with post() as response:
                        answer = json.loads(json.load(response)["text"])
                    self.assertEqual(answer["answer"], "Hello!")
                    send.assert_called_once()
                    self.assertIs(send.call_args.args[3]["think"], False)
                    self.assertEqual(send.call_args.args[5], 30)
                finally:
                    server.shutdown()
                    thread.join()
