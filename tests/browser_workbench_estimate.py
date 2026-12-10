"""Exercise the real Check cost and context dialog with fixture-only connections."""

from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from browser_public_release import StaticPageHandler


OUTCOMES = {
    "empty": ("Choose a model or enable a connected model",),
    "known": ("estimated API cost", "Context limit unknown", "Eligible for the first stage."),
    "unknown": ("API price unknown", "Blocked: Prices are unknown", "No model can start"),
    "context": ("Fits configured 1,048,576-token context", "Eligible for the first stage."),
}


def check(browser, origin, width, height, scenario):
    page = browser.new_page(
        viewport=dict(width=width, height=height), is_mobile=width < 500,
        has_touch=width < 500, reduced_motion="reduce", service_workers="block",
    )
    posts = []

    def guard(route):
        request = route.request
        if not request.url.startswith(origin + "/"):
            return route.abort()
        path = urlsplit(request.url).path
        if request.method != "GET":
            posts.append((request.method, path))
            return route.abort()
        if path == "/api/relay":
            return route.fulfill(json={"runtime": "hosted"})
        if path.startswith("/api/"):
            return route.fulfill(status=404, json={})
        return route.continue_()

    try:
        page.route("**/*", guard)
        page.goto(origin + "/workbench")
        if scenario != "empty":
            page.evaluate("""scenario => {
                const provider = scenario === "unknown" ? "openrouter" : "gemini";
                const model = scenario === "unknown" ? "openrouter/free" : "gemini-2.5-flash-lite";
                const id = provider + ":" + model;
                providerKeyStore.set(provider, "fixture-only");
                routingPool[id] = {enabled: true};
                selectedSlots.primary = id;
                if (scenario === "unknown") document.querySelector("#cost-limit").value = "0.01";
                renderSlotControls();
                syncForm();
            }""", scenario)
        if scenario == "context":
            # Exercise the actual form change event, not a prefilled routing value.
            page.locator("#settings-open").evaluate("el => el.click()")
            page.locator("#advanced-settings > summary").click()
            row = page.locator("#routing-pool details").filter(
                has=page.get_by_text("Gemini 2.5 Flash-Lite", exact=True))
            row.locator("summary").click()
            field = row.get_by_label("Context window (tokens)")
            field.fill("1048576")
            field.press("Tab")
            assert field.evaluate("el => el.validity.valid"), "Model-sized allowance rejected by form"
            page.get_by_role("button", name="Close settings").click()
        page.locator("#goal").fill("Hi")
        page.locator("#composer-tools summary").click()
        trigger = page.get_by_role("button", name="Check cost and context")
        trigger.press("Enter")
        dialog = page.get_by_role("dialog", name="Before you run")
        expect(dialog).to_be_visible()
        expect(dialog).to_contain_text("No request is sent by this check.")
        for fragment in OUTCOMES[scenario]:
            expect(dialog).to_contain_text(fragment)
        box = dialog.bounding_box()
        assert box and box["x"] >= -1 and box["x"] + box["width"] <= width + 1, box
        page.keyboard.press("Escape")
        expect(dialog).not_to_be_visible()
        expect(page.locator("#composer-tools > summary")).to_be_focused()
        assert not posts, posts
        print(f"PASS estimate {scenario} at {width}x{height}", flush=True)
    finally:
        page.close()


def main():
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(StaticPageHandler, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(
                    executable_path=os.getenv("HALO_TEST_CHROMIUM") or None, args=["--no-sandbox"])
                try:
                    for width, height in ((320, 600), (390, 844), (1280, 840)):
                        for scenario in OUTCOMES:
                            check(browser, f"http://127.0.0.1:{server.server_port}", width, height, scenario)
                finally:
                    browser.close()
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
