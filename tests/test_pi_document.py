import unittest
from unittest.mock import Mock
import pi_document

class PiDocumentTests(unittest.TestCase):
    local = {"provider":"ollama","model":"qwen3:4b","name":"note.md","text":"Old title\n","request":"Fix the title."}

    def test_cloud_gate_and_unknown_fields_fail_before_sidecar(self):
        runner = Mock()
        cloud = dict(self.local, provider="gemini", model="gemini-3.5-flash-lite", api_key="fixture")
        for body in (cloud, dict(cloud, consent=True, strict_zero_cost=True),
                     dict(cloud, consent=True, local_only=True), dict(self.local, filename="/path")):
            with self.assertRaises(pi_document.EditError):
                pi_document.edit(body, runner=runner)
        runner.assert_not_called()

    def test_returns_only_the_verified_unsaved_copy(self):
        body = dict(self.local,provider="gemini",model="gemini-3.5-flash-lite",consent=True,api_key="fixture")
        runner = Mock(return_value={"status":"document-edit-ready","documentEdit":{
            "name":"note.md","before":"Old title\n","after":"New title\n","saved":False}})
        self.assertEqual(pi_document.edit(body,runner=runner),{"text":"New title\n"})
        self.assertEqual(runner.call_args.args[0]["api_key"],"fixture")
        runner.return_value["documentEdit"]["before"]="Wrong document"
        with self.assertRaises(pi_document.EditError):
            pi_document.edit(body,runner=runner)
