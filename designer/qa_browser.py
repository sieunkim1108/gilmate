"""Run from repo root with Playwright, Edge and backend dependencies."""
from pathlib import Path
from urllib.parse import urlparse

from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright, expect

from developer.backend.app import create_app

root = Path(__file__).parent / "prototype"
api = TestClient(create_app(mode="synthetic", environment="development"))
scenario = "ok"


def respond(route):
    req = route.request
    path = urlparse(req.url).path
    if path in ("/", "/styles.css", "/app.js"):
        return route.fulfill(path=root / (path[1:] or "index.html"))
    if not path.startswith("/api/"):
        return route.abort()
    data = api.request(req.method, path, content=req.post_data,
                       headers={"content-type": "application/json"}).json()
    if path.endswith("recommendations"):
        if scenario == "error":
            return route.fulfill(status=503, json={})
        if scenario == "partial":
            data.update(partial=True, warnings=["some_candidates_unavailable"])
            data["routes"] = data["routes"][:1]
        if scenario in ("unsupported_area", "no_eligible_routes"):
            data.update(status="no_results", reason=scenario, routes=[])
    route.fulfill(json=data)


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", headless=True)
    print(browser.version)
    page = browser.new_page(reduced_motion="reduce")
    page.route("**/*", respond)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(3500)
    loc = page.locator

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width

    for width, scale in [(w, 100) for w in (320, 360, 390, 768, 1024, 1440)] + [(320, 200)]:
        page.set_viewport_size({"width": width, "height": 800})
        page.goto("http://gilmate.test/")
        page.add_style_tag(content=f"html {{font-size:{scale}%}}")
        loc("#demo-search").click()
        expect(loc("#place-picker")).to_be_visible()
        fits()
        for key in ["Escape", "ArrowDown", "Enter"]:
            page.keyboard.press(key)
        expect(loc("#selected-place")).to_be_visible()
        loc("#find-button").click()
        cards = loc(".route-card")
        expect(cards.first).to_be_visible()
        fits()
        cards.first.press("Enter")
        if width <= 720:
            loc("#show-detail").press("Enter")
            loc("#next-route").press("Enter")
            expect(loc("#route-position")).to_have_text(f"2 / {cards.count()}")
            expect(loc("#detail-title")).to_have_text(cards.nth(1).locator(".card-title").text_content())
            expect(loc("#route-canvas")).to_be_visible()
            fits()
            loc("#back-to-list").press("Enter")
            expect(cards.nth(1)).to_be_focused()
            expect(cards.nth(1)).to_have_attribute("aria-pressed", "true")
        else:
            expect(loc("#route-canvas")).to_be_visible()
        print(width, scale, "OK")
    for scenario in ("unsupported_area", "no_eligible_routes", "error", "partial"):
        loc("#find-button").click()
        if scenario == "partial":
            expect(loc("#partial-notice")).to_be_visible()
            expect(loc("#route-switcher")).to_be_hidden()
        else:
            expect(loc("#result-state")).to_have_attribute("data-state", "error" if scenario == "error" else "empty")
            expect(cards).to_have_count(0)
        fits()
        print(scenario, "OK")
    # Hold responses until the user has cancelled, without a real server.
    pending = []
    page.route("**/recommendations", lambda route: pending.append(route))
    with page.expect_request("**/recommendations"):
        loc("#partial-retry").click()
    expect(loc("#cancel-request")).to_be_visible()
    loc("#cancel-request").click()
    expect(loc("#find-button")).to_be_focused()
    expect(loc("#result-state")).to_have_attribute("data-state", "idle")
    pending.pop().abort()
    loc("#clear-place").click()
    page.route("**/places/search", lambda route: pending.append(route))
    with page.expect_request("**/places/search"):
        loc("#demo-search").click()
    page.keyboard.press("Escape")
    pending.pop().abort()
    expect(loc("#place-picker")).to_be_hidden()
    expect(loc("#place-input")).to_have_value("데모")
    expect(loc("#demo-search")).to_be_enabled()
    print("cancel / Escape OK")
    assert not errors, errors
    browser.close()
