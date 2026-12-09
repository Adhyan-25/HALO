import io
import json
import unittest
from unittest.mock import patch

import providers


class OllamaLearningTests(unittest.TestCase):
    digest = "sha256:" + "1" * 64
    name = "tiny:latest"

    def test_tags_only_provide_unambiguous_exact_complete_digests(self):
        payload = {"models": [
            {"name": self.name, "model": self.name, "digest": "1" * 64},
            {"name": "ambiguous:latest", "digest": "2" * 64},
            {"name": "ambiguous:latest", "digest": "3" * 64},
            {"name": "short:latest", "digest": "a" * 12},
            {"name": "wrong:latest", "model": "another", "digest": "1" * 64},
        ]}
        with patch.object(providers.urllib.request, "urlopen", return_value=io.BytesIO(json.dumps(payload).encode())):
            self.assertEqual(providers._ollama_tags(), {self.name: self.digest,
                             "ambiguous:latest": None, "short:latest": None, "wrong:latest": None})

    def test_verification_before_and_after_uses_one_inference(self):
        for after, response_name, expected, verified in [
            (self.digest, self.name, self.digest, True),
            ("sha256:" + "2" * 64, self.name, self.digest, False),
            (self.digest, "tiny", self.digest, False),
            (self.digest, self.name, None, False),
        ]:
            with self.subTest(after=after, response_name=response_name, expected=expected), patch.object(
                providers, "_ollama_tags", side_effect=[{self.name: self.digest}, {self.name: after}]
            ) as tags, patch.object(providers, "_relay_request", return_value={"model": response_name}) as call:
                result = providers.relay_stage("ollama", self.name, "one prompt", 100, expected_local_digest=expected)
                call.assert_called_once()
                self.assertEqual("model_version" in result, verified)
                self.assertEqual("verified_inference_ms" in result, verified)
                if not expected:
                    tags.assert_not_called()
                if verified:
                    self.assertEqual(tags.call_count, 2)

    def test_cloud_provider_cannot_accept_local_digest(self):
        with patch.object(providers, "_ollama_tags") as tags:
            with self.assertRaisesRegex(ValueError, "local Ollama digest"):
                providers.relay_stage("gemini", "sample", "one prompt", 100, expected_local_digest=self.digest)
            tags.assert_not_called()
