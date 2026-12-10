"""Workbench -> real Pi subprocess -> synthetic loopback Ollama -> edited file."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
from threading import Thread
from unittest.mock import patch

import app
from playwright.sync_api import expect, sync_playwright


class Daemon(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass
    def answer(self,payload):
        raw=json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def do_GET(self):
        assert self.path=="/api/tags"
        self.answer({"models":[{"name":"fixture:latest","digest":"a"*64,"size":4567}]})
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path=="/api/show":
            assert body["model"]=="fixture:latest"
            return self.answer({"capabilities":["tools"]})
        assert self.path=="/api/chat"
        assert body["model"]=="fixture:latest"
        history=body["messages"]
        assert history[0]["role"]=="system"
        assert all("old ordinary chat" not in msg["content"] for msg in history)
        if history[-1]["role"]=="tool":
            assert history[-1]["content"]=="# Draf"
            name,args="propose_document_edit",{"text":"# Draft"}
        else:
            assert all("# Draf" not in msg["content"] for msg in history)
            name,args="read_approved_excerpt",{"id":"attachment"}
        self.answer({"model":"fixture:latest","done":True,"message":{"role":"assistant","content":"",
          "tool_calls":[{"function":{"name":name,"arguments":args}}]}})


if __name__=="__main__":
    config={"local_model":"fixture:latest","local_models":["fixture:latest"],"local_model_versions":{}}
    with tempfile.TemporaryDirectory() as folder, patch.object(app,"DATA",Path(folder)), \
         patch.object(app,"settings",return_value=config), patch.object(app,"discover_local_model"), \
         patch.object(app.Handler,"log_message"), patch.dict(os.environ,{"HALO_PI_DOCUMENT_PREVIEW":"1"}), \
         ThreadingHTTPServer(("127.0.0.1",11434),Daemon) as stub, app.create_server(0) as main, sync_playwright() as pw:
        for s in (stub,main):
            Thread(target=s.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
        for width in (320,1440):
            page=browser.new_page(viewport={"width":width,"height":860},accept_downloads=True)
            origin=f"http://127.0.0.1:{main.server_port}"
            page.route("**/*",lambda route:route.continue_() if route.request.url.startswith(origin+"/") else route.abort())
            page.goto(origin+"/workbench")
            page.wait_for_function("runtimeInfo.pi_document_preview===true && historyBackendReady")
            page.evaluate("pickComposerRoute('ollama:fixture:latest')")
            page.locator("#attach-document-file").set_input_files(
                {"name":"notes.md","mimeType":"text/markdown","buffer":b"# Draf"})
            page.get_by_role("radio",name="Edit document").check()
            page.locator("#goal").fill("Correct the title")
            page.locator("#run-button").click()
            result=page.locator("#document-result")
            expect(result.get_by_text("# Draft",exact=True)).to_be_visible(timeout=20000)
            with page.expect_download() as d:
                result.get_by_role("button",name="Download edited copy").click()
            assert d.value.suggested_filename=="notes-edited.md"
            assert Path(d.value.path()).read_text(encoding="utf-8")=="# Draft"
            assert page.evaluate("runs.length")==0
            page.close()
            print(f"PASS {width}px: browser -> Python -> Pi -> native loopback tool round-trip -> edited copy")
        browser.close()
        for s in (stub,main):
            s.shutdown()
