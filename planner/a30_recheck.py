"""Offline observations only. Run with the reviewed developer tree on PYTHONPATH."""
import asyncio
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

os.environ.update(GILMATE_ENV="test", GILMATE_MODE="synthetic", GRAPHHOPPER_API_KEY="")
import httpx
from developer.backend import test_api as api
from developer.backend import providers
from unittest.mock import patch

api.REQ["duration_minutes"] = 30
query = {"q": "서울숲역 4번 출구"}


def fixture(case):
    events = []
    start = time.monotonic()

    async def respond(request):
        search = request.url.path.endswith("/geocode")
        seed = "S" if search else json.loads(request.content)["round_trip.seed"]
        events.append((seed, round(1000 * (time.monotonic() - start))))
        if case == "429" and not search:
            return httpx.Response(429, headers={"Retry-After": "30"})
        if case in ("timeout", "partial") and not (case == "partial" and seed == 0):
            await asyncio.sleep(6)
        await asyncio.sleep(.1)
        if search:
            return httpx.Response(200, json={"hits": [
                {"name": query["q"], "point": {"lat": 0, "lng": 0}}]})
        return httpx.Response(200, json=api.mock_path(seed))

    return api.mocked_live(respond), events


def observations():
    async def sessions():
        client, events = fixture("normal")
        transport = httpx.ASGITransport(app=client.app)
        async with (
            httpx.AsyncClient(transport=transport, base_url="http://test") as a,
            httpx.AsyncClient(transport=transport, base_url="http://test") as b,
        ):
            results = await asyncio.gather(a.post(api.SEARCH, json=query),
                                           b.post(api.SEARCH, json=query))
            print("two sessions", [r.status_code for r in results], events)
    asyncio.run(sessions())
    client, events = fixture("normal")
    print("no configured budget", client.post(api.SEARCH, json=query).status_code, events)
    for case in ("normal", "429", "partial", "timeout"):
        client, events = fixture(case)
        if case in ("normal", "timeout"):
            print(case, "search", client.post(api.SEARCH, json=query).status_code)
        res = client.post(api.ROUTES, json=api.REQ)
        body = res.json()
        print(case, res.status_code, res.headers.get("Retry-After"), body.get("partial"),
              body.get("warnings"), len(body.get("routes", [])), events)
        if case == "429":
            print("post-429 search", client.post(api.SEARCH, json=query).status_code, events)

    async def cancel():
        client, events = fixture("normal")
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=client.app),
                                     base_url="http://test") as c:
            task = asyncio.create_task(c.post(api.ROUTES, json=api.REQ))
            await asyncio.sleep(.05)
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            print("cancel at 50ms", events)
    asyncio.run(cancel())
    # Isolate app deadlines from the adapter's earlier 2s timeout.
    with patch.object(providers, "PROVIDER_TIMEOUT_SECONDS", 10):
        for case in ("partial", "timeout"):
            client, events = fixture(case)
            if case == "timeout":
                print("search deadline", client.post(api.SEARCH, json=query).status_code)
            r = client.post(api.ROUTES, json=api.REQ)
            print("app deadline", case, r.status_code, r.json().get("warnings"), events)


def browser_cases():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        print("Chrome", browser.version)
        for target in sys.argv[2:]:
            for width, size in [(w, s) for w in (320, 390, 1280) for s in (100, 200)]:
                client, events = fixture("normal")
                page = browser.new_page(viewport={"width": width, "height": 844},
                                        permissions=[], service_workers="block")
                page.set_default_timeout(3000)
                page.add_init_script("""window.geoCount=0; navigator.geolocation.getCurrentPosition=
                    (ok,fail)=>{window.geoCount++;if(fail)fail({code:1})}""")

                def handle(route):
                    req = route.request
                    u = urlsplit(req.url)
                    if u.netloc != "pilot.invalid":
                        return route.abort()
                    if u.path in ("/", "/app.js", "/styles.css") and target != "runtime":
                        return route.fulfill(path=Path(target) / (u.path[1:] or "index.html"))
                    if not u.path.startswith("/api/") and u.path not in ("/", "/app.js", "/styles.css"):
                        return route.abort()
                    r = client.request(req.method, u.path, content=req.post_data,
                                       headers={"content-type": "application/json"})
                    route.fulfill(status=r.status_code, body=r.content,
                                  content_type=r.headers["content-type"],
                                  headers={"Retry-After": r.headers.get("Retry-After", "")})
                page.route("**/*", handle)
                try:
                    page.goto("https://pilot.invalid/")
                    field = page.locator("#place-input")
                    page.wait_for_selector("#place-input:enabled")
                    page.add_style_tag(content="html{font-size:%d%%!important}" % size)
                    body = page.locator("body").inner_text()
                    missing = [k for k in ("공개 장소", "GraphHopper", "독일", "5주") if k not in body]
                    print(target, width, size, "missing", len(missing), "overflow",
                          page.evaluate("document.documentElement.scrollWidth>innerWidth"))
                    if size != 100 or width != 390:
                        continue
                    field.focus()
                    page.context.new_cdp_session(page).send("Input.imeSetComposition",
                        {"text": "서울숲", "selectionStart": 3, "selectionEnd": 3})
                    page.wait_for_timeout(550)
                    print("during composition", len(events))
                    field.fill(query["q"])
                    page.wait_for_timeout(650)
                    print("before submit", len(events))
                    field.press("ArrowDown")
                    field.press("Enter")
                    page.locator("#find-button").press("Enter")
                    page.locator(".route-card").first.wait_for()
                    page.locator(".route-card").first.press("Enter")
                    if page.locator("#show-detail").is_visible():
                        page.locator("#show-detail").press("Enter")
                    page.locator("#back-to-list").wait_for()
                    print("geo", page.evaluate("geoCount"), "diagram", page.is_visible("#route-canvas"),
                          "source links", page.locator('a[href*="graphhopper"],a[href*="openstreetmap"]').count(), "provider",
                          "GraphHopper" in page.locator("body").inner_text())
                    page.locator("#back-to-list").press("Enter")
                    print("focus", page.evaluate("document.activeElement.id||document.activeElement.className"))
                    client, events = fixture("429")
                    page.reload()
                    page.wait_for_selector("#place-input:enabled")
                    field.fill(query["q"])
                    page.wait_for_timeout(650)
                    field.press("ArrowDown")
                    field.press("Enter")
                    page.locator("#find-button").press("Enter")
                    page.wait_for_function("document.body.innerText.includes('30초')")
                    print("429", "input kept", bool(field.input_value()),
                          "disabled", page.locator("#find-button").is_disabled())
                finally:
                    page.close()
        browser.close()


if __name__ == "__main__":
    if sys.argv[1] == "browser":
        browser_cases()
    else:
        observations()
