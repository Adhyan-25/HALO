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

    def test_frozen_preview_never_falls_back_to_an_installed_node(self):
        from pathlib import Path
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "pi-harness"
            root.mkdir()
            script = root / "edit-document.mjs"
            script.touch()
            (root / "node_modules" / "@earendil-works" / "pi-agent-core").mkdir(parents=True)
            with patch.object(pi_document, "ROOT", root), patch.object(pi_document, "SCRIPT", script), \
                    patch.object(pi_document.sys, "frozen", True, create=True), \
                    patch.object(pi_document.shutil, "which", return_value="unexpected-node.exe"), \
                    patch.dict("os.environ", {"HALO_PI_DOCUMENT_PREVIEW":"1"}):
                self.assertFalse(pi_document.available())
                (root / "node.exe").touch()
                self.assertTrue(pi_document.available())
                with patch.dict("os.environ", {}, clear=True):
                    self.assertTrue(pi_document.available())
                with self.assertRaisesRegex(pi_document.EditError, "available only in the source preview"):
                    pi_document.edit(dict(self.local, provider="gemini", model="gemini-3.5-flash-lite",
                                          api_key="fixture", consent=True), runner=Mock())
                with patch.dict("os.environ", {"HALO_PI_DOCUMENT_PREVIEW":"0"}):
                    self.assertFalse(pi_document.available())
