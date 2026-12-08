import io
import json
import unittest
from unittest.mock import patch

import app
import providers


class TaskProviderTests(unittest.TestCase):
    def test_discovery_exposes_all_installed_models(self):
        payload = {"models": [{"name": "tiny:latest"}, {"name": "large:7b"}, {"name": "tiny:latest"}]}
        with patch.dict("os.environ", {"OLLAMA_MODEL": ""}), patch.object(
            providers.urllib.request, "urlopen", return_value=io.BytesIO(json.dumps(payload).encode())
        ):
            self.assertEqual(providers.discover_local_model(), "tiny:latest")
            self.assertEqual(providers.settings()["local_models"], ["tiny:latest", "large:7b"])

    def test_general_ollama_stages_request_json_without_citation_schema(self):
        response = {"message": {"content": '{"answer":"Hello","handoff":"Hello"}'}, "prompt_eval_count": 10, "eval_count": 12}
        with patch.object(providers, "_relay_request", return_value=response) as request:
            result = providers.relay_stage("ollama", "tiny:latest", "Answer", 1000, "solve")
        self.assertEqual(request.call_args.args[3]["format"], "json")
        self.assertEqual(request.call_args.args[3]["model"], "tiny:latest")
        self.assertEqual(result["output_tokens"], 12)

    def test_direct_python_endpoint_explicitly_declares_its_supported_workflow(self):
        with self.assertRaisesRegex(ValueError, "Workbench for general tasks"):
            app.inputs({"workflow": "general", "goal": "Explain this"})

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
