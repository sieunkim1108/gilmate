"""Run from repo root with python -m developer.infra.browser_e2e."""
import os
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from threading import Thread

import uvicorn
from playwright.sync_api import expect, sync_playwright


@contextmanager
def serve(mode):
    from developer.backend.app import create_app

    app = create_app(mode=mode, environment="test", api_key="")
    server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="warning"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Local server startup failed")
                time.sleep(0.05)
            yield f"http://127.0.0.1:{port}"
        finally:
            server.should_exit = True
            thread.join(5)
            if thread.is_alive():
                raise RuntimeError("Local server shutdown timed out")


def main():
    # Keep inherited credentials out of both the app and browser subprocesses.
    os.environ.update(GILMATE_ENV="test", GILMATE_MODE="synthetic", GRAPHHOPPER_API_KEY="")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("E2E_CHANNEL", "chrome"))
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.set_default_timeout(6000)
            errors = []
            page.on("pageerror", errors.append)
            with serve("synthetic") as url:
                subprocess.run(
                    [sys.executable, "-m", "developer.infra.smoke_test"],
                    env={**os.environ, "GILMATE_BASE_URL": url, "NO_PROXY": "127.0.0.1"},
                    check=True, timeout=45,
                )
                page.goto(url)
                page.click("#demo-search")
                page.click("#place-option-0")
                expect(page.locator("#location-action")).to_be_hidden()
                with page.expect_response(url + "/api/v1/recommendations") as result:
                    page.click("#find-button")
                data = result.value.json()
                assert data["data_mode"] == "synthetic"
                expect(page.locator("#route-list button")).to_have_count(len(data["routes"]))
                page.click("#show-detail")
                expect(page.locator("#route-canvas")).to_be_visible()
                expect(page.locator("#diagram-error")).to_be_hidden()
                page.click("#back-to-list")
                expect(page.locator("#route-list")).to_be_visible()
                print("PASS synthetic search, recommendation, diagram, list")
            with serve("live") as url:
                page.goto(url)
                expect(page.locator("#config-retry")).to_be_visible()
                expect(page.locator("#place-input")).to_be_disabled()
                expect(page.locator("#find-button")).to_be_disabled()
                expect(page.locator("#location-action")).to_be_hidden()
                print("PASS live without credentials blocked")
            assert not errors, errors
        finally:
            browser.close()


if __name__ == "__main__":
    main()
