"""A synthetic two-page PDF and text file, parsed locally in a real browser."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
from threading import Thread
from unittest.mock import patch

import app
from playwright.sync_api import expect, sync_playwright
from browser_workbench_chat import QuietHandler


def fixture_pdf(pages):
    objects = ["<< /Type /Catalog /Pages 2 0 R >>",
               "<< /Type /Pages /Kids [" + " ".join(f"{4 + i*2} 0 R" for i in range(len(pages))) +
               f"] /Count {len(pages)} >>",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i, text in enumerate(pages):
        stream = f"BT /F1 12 Tf 40 700 Td ({text}) Tj ET" if text else ""
        objects.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                       f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + i*2} 0 R >>")
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    raw = bytearray(b"%PDF-1.7\n")
    offsets = []
    for index, obj in enumerate(objects, 1):
        offsets.append(len(raw))
        raw.extend(f"{index} 0 obj\n{obj}\nendobj\n".encode("ascii"))
    xref = len(raw)
    raw.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets:
        raw.extend(f"{offset:010} 00000 n \n".encode("ascii"))
    raw.extend(f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    return bytes(raw)


def verify(page, origin, path):
    requests = []
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("request", lambda req: requests.append((req.url, req.method)))
    page.route("**/*", lambda route: route.continue_()
               if route.request.url.startswith(origin + "/") else route.abort())
    page.goto(origin + path)
    picker = page.locator("#attach-document-file")
    expect(picker).to_have_attribute("accept", ".txt,.md,text/plain,text/markdown,image/png,image/jpeg,image/webp,.pdf,application/pdf")
    if path == "/workbench":
        page.wait_for_function("() => historyBackendReady")
    baseline = page.evaluate("[runs.length, localStorage.getItem(HISTORY_STORAGE_KEY)]")
    cases = [
        {"name":"brief.pdf","mimeType":"application/pdf","buffer":fixture_pdf(["Header", "Launch schedule: Friday."])},
        {"name":"team.md","mimeType":"text/markdown","buffer":b"Team notes.\nLaunch schedule: Monday."},
    ]
    picker.set_input_files(cases)
    expect(page.get_by_text("2 attached files", exact=True)).to_be_visible()
    expect(page.get_by_role("radio", name="Document analysis")).to_be_disabled()
    page.locator("#goal").fill("Launch schedule")
    page.locator("#run-button").click()
    result = page.locator("#document-result")
    expect(result.get_by_text("brief.pdf · page 2 · line 1", exact=True)).to_be_visible()
    expect(result.get_by_text("team.md · line 2", exact=True)).to_be_visible()
    assert any(url.endswith("pdf.worker.min.mjs") for url, _ in requests), requests
    assert not any(method == "POST" or not url.startswith(origin + "/") for url, method in requests)
    assert page.evaluate("[runs.length, localStorage.getItem(HISTORY_STORAGE_KEY)]") == baseline
    picker.set_input_files({"name":"scan.pdf","mimeType":"application/pdf","buffer":fixture_pdf([""])})
    expect(page.locator("#notice")).to_contain_text("Scanned PDFs need OCR")
    assert result.is_hidden()
    picker.set_input_files({"name":"broken.pdf","mimeType":"application/pdf","buffer":b"%PDF-1.7 garbage"})
    expect(page.locator("#notice")).to_contain_text("unreadable or password-protected")
    assert result.is_hidden()
    picker.set_input_files({"name":"too-many.pdf","mimeType":"application/pdf","buffer":fixture_pdf(["Some text"] * 21)})
    expect(page.locator("#notice")).to_contain_text("up to 20 pages")
    assert result.is_hidden()
    assert not errors, errors


if __name__ == "__main__":
    if not (app.WEB / "vendor/halo-pdf/ready.json").exists():
        raise SystemExit("Run npm ci and npm run stage:pdf before testing PDF source mode.")
    headers = next(rule["headers"] for rule in json.loads((app.WEB.parent / "vercel.json").read_text())["headers"]
                   if rule["source"].endswith("/pdf.worker.min.mjs"))
    class StaticPDFPages(QuietHandler):
        def end_headers(self):
            if self.path.endswith("/pdf.worker.min.mjs"):
                for header in headers:
                    self.send_header(header["key"], header["value"])
            super().end_headers()

    with tempfile.TemporaryDirectory() as folder, patch.object(app, "DATA", Path(folder)), \
         patch.object(app, "discover_local_model"), patch.object(app, "server_providers", return_value={}), \
         patch.object(app.Handler, "log_message"), app.create_server(0) as standalone, \
         ThreadingHTTPServer(("127.0.0.1", 0), partial(StaticPDFPages, directory=app.WEB)) as static, sync_playwright() as pw:
        with pw.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM")) as browser:
            for server, flavor, url in ((standalone, "standalone", "/workbench"), (static, "static", "/workbench.html")):
                Thread(target=server.serve_forever, daemon=True).start()
                origin = f"http://127.0.0.1:{server.server_port}"
                for width in (320, 390, 1440):
                    page = browser.new_page(viewport={"width":width, "height":900}, reduced_motion="reduce")
                    verify(page, origin, url)
                    page.close()
                    print(f"PASS {flavor} {width}px: PDF worker, page/line citations, no upload/history, scan/malformed/limits fail closed")
                server.shutdown()
