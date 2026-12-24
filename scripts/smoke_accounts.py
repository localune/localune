"""Fresh accounts deployment only. Never accept a URL or operator credentials from the environment."""

import re
import secrets
import time

import httpx


def setup_url(log, origin):
    # The supervisor writes this once. Keep the fragment out of test output.
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        with log.open() as stream:
            for line in stream:
                match = re.search(re.escape(origin) + r"/#\S+", line)
                if match:
                    return match[0]
        time.sleep(0.25)
    raise RuntimeError("The isolated launcher did not issue a first-run link")


def onboard(client, log):
    from playwright.sync_api import expect, sync_playwright

    origin = str(client.base_url).rstrip("/")
    assert client.get("/api/auth").json()["setup_required"]
    assert client.get("/api/runs").status_code == 401
    link = setup_url(log, origin)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(link)
        page.get_by_label("Username", exact=True).fill("qa-owner")
        password = secrets.token_urlsafe(27)
        page.locator('input[type="password"]').first.fill(password)
        page.get_by_label("Confirm password", exact=True).fill(password)
        page.locator("button[type=submit]").click()
        expect(page.get_by_role("heading", name="What will you create?")).to_be_visible(timeout=20000)
        assert page.url != link
        for cookie in page.context.cookies():
            client.cookies.set(cookie["name"], cookie["value"])
        client.headers["Origin"] = origin
        assert client.get("/api/auth").json()["authenticated"]
        # The account and sign-out controls change the usable width.
        for width in (1440, 390, 320):
            page.set_viewport_size({"width": width, "height": 844})
            for path, heading in [
                ("chat", "What will you create?"),
                ("settings", "Settings"),
                ("talk", "Talk to an avatar"),
                ("models", "Models"),
                ("workflows", "Workflows"),
                ("studio", "Materials"),
                ("studio/projects", "Projects"),
                ("video-swap", "Video Swap"),
                ("live", "Live"),
                ("home", "Station dashboard"),
            ]:
                page.goto(f"{origin}/#/{path}")
                page.locator("main").get_by_role("heading", name=heading, exact=True).first.wait_for()
                if path == "workflows":
                    expect(page.locator(".workflow-card")).to_have_count(4)
                    page.locator('a[href="#/studio/series"]').click()
                    expect(page.get_by_role("button", name="New episode")).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                        width,
                        "series",
                    )
                if path == "talk":
                    page.locator("main input[type=file]").first.wait_for(state="attached")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, path)
        assert not errors, errors
        browser.close()
    print("PASS: private setup link, administrator sign-up and signed-in desktop and mobile layouts")


def isolation(client, run_id):
    credentials = {"username": "qa-guest", "password": secrets.token_urlsafe(27)}
    client.post("/api/admin/users", json=credentials).raise_for_status()
    origin = str(client.base_url).rstrip("/")
    with httpx.Client(base_url=origin, trust_env=False, headers={"Origin": origin}) as visitor:
        visitor.post("/api/auth/login", json=credentials).raise_for_status()
        assert visitor.get("/api/admin/users").status_code == 403
        assert visitor.get("/api/runs").json() == []
        assert client.get(f"/api/runs/{run_id}").status_code == 200
        for suffix in ("", "/stream"):
            with visitor.stream("GET", f"/api/runs/{run_id}{suffix}") as reply:
                assert reply.status_code in (403, 404), reply.status_code
        previous = dict(visitor.cookies)
        assert previous
        visitor.post("/api/auth/logout").raise_for_status()
        visitor.cookies.update(previous)
        assert visitor.get("/api/runs").status_code == 401
    print("PASS: guest separation, private run events and session revocation")
