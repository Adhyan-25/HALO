import io
import json
import unittest
from unittest.mock import patch

import app
import providers


class TaskProviderTests(unittest.TestCase):
    def test_download_does_not_change_the_existing_auto_model(self):
        with patch.dict("os.environ", {"OLLAMA_MODEL": ""}), patch.object(
            providers, "_discovered_local_model", "old:latest"
        ), patch.object(providers, "_installed_local_models", []), patch.object(
            providers, "_installed_local_versions", {}
        ), patch.object(providers, "_ollama_tags", return_value={"new:latest": "", "old:latest": ""}):
            self.assertEqual(providers.discover_local_model(), "old:latest")

    def test_discovery_exposes_all_installed_models(self):
        payload = {"models": [{"name": "tiny:latest"}, {"name": "large:7b"}, {"name": "tiny:latest"}]}
        with patch.dict("os.environ", {"OLLAMA_MODEL": ""}), patch.object(
            providers.urllib.request, "urlopen", return_value=io.BytesIO(json.dumps(payload).encode())
        ):
            self.assertEqual(providers.discover_local_model(), "tiny:latest")
            self.assertEqual(providers.settings()["local_models"], ["tiny:latest", "large:7b"])

    def test_general_ollama_stages_request_json(self):
        response = {"message": {"content": '{"answer":"Hello","handoff":"Hello"}'}, "prompt_eval_count": 10, "eval_count": 12}
        with patch.object(providers, "_relay_request", return_value=response) as request:
            result = providers.relay_stage("ollama", "tiny:latest", "Answer", 1000, "solve")
        self.assertEqual(request.call_args.args[3]["format"], "json")
        self.assertEqual(request.call_args.args[3]["model"], "tiny:latest")
        self.assertEqual(result["output_tokens"], 12)

    def test_quick_qwen_greeting_bounds_generation(self):
        with patch.object(providers, "_relay_request", return_value={}) as request:
            providers.relay_stage("ollama", "qwen3:4b", "Hello!", 1000, "solve", quick_greeting=True)
        body = request.call_args.args[3]
        self.assertEqual(body["format"]["required"], ["answer", "handoff"])
        self.assertEqual(body["messages"][-1], {"role": "user", "content": "Hello!"})
        self.assertEqual(body["messages"][0]["role"], "system")
        self.assertIs(body["think"], False)
        self.assertEqual(body["options"]["num_predict"], 96)
        self.assertEqual(request.call_args.args[5], 30)

    def test_qwen_followup_contract_and_hardware_safe_context(self):
        response = {"message": {"content": '{"answer":"I am HALO.","handoff":"Identified HALO."}'}}
        with patch.object(providers, "_relay_request", return_value=response) as request:
            result = providers.relay_stage("ollama", "qwen3:4b", "whats your name", 420, "solve", local_context=4096)
            body = request.call_args.args[3]
            self.assertIs(body["think"], False)
            self.assertEqual(body["format"]["required"], ["answer", "handoff"])
            self.assertEqual(body["options"], {"num_predict":420,"temperature":0,"num_ctx":4096})
            self.assertEqual(json.loads(result["text"])["answer"], "I am HALO.")
            providers.relay_stage("ollama", "qwen3:4b", "Check the reply", 200, "assess")
            self.assertEqual(request.call_args.args[3]["format"]["required"], ["passed", "explanation", "issues"])
            self.assertEqual(request.call_count, 2)

    def test_openrouter_alias_passes_through_without_changing_other_providers(self):
        model = "~team/model:free"
        response = {"choices": [{"message": {"content": '{"answer":"Mocked"}'}}]}
        with patch.object(providers, "_relay_request", return_value=response) as request:
            providers.relay_stage("openrouter", model, "Answer", 1000, "solve", "fixture")
            self.assertEqual(request.call_args.args[3]["model"], model)
            with self.assertRaisesRegex(ValueError, "valid model identifier"):
                providers.relay_stage("openai", model, "Answer", 1000, "solve", "fixture")
            self.assertEqual(request.call_count, 1)

    def test_desktop_serves_the_shared_task_engine_and_composer_assets(self):
        for url in ["/general-workflow.js", "/task-routing-ui.js", "/task-routing.css", "/composer.css",
                    "/model-catalogue.js"]:
            self.assertIn(url, app.ASSETS)
            self.assertTrue((app.WEB / app.ASSETS[url][0]).is_file())


if __name__ == "__main__":
    unittest.main()
