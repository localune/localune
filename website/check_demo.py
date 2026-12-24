"""Opt-in browser checks against a full local build or a Pages preview."""

import argparse
from urllib.parse import urlsplit

from playwright.sync_api import Browser, expect, sync_playwright


def exercise(browser: Browser, base: str, prefix: str, width: int) -> None:
    page = browser.new_page(viewport={"width": width, "height": 860})
    page.set_default_timeout(12000)
    page.goto(base + prefix, wait_until="domcontentloaded")
    problems = []
    page.on("pageerror", lambda exc: problems.append(str(exc)))

    def check_request(request):
        url = urlsplit(request.url)
        if b"demo-test-input" in (request.post_data_buffer or b"") or "demo-test-input" in request.url:
            problems.append(f"Unexpected draft in request to {url.path}")
        # Production Pages may send performance metrics as the landing page unloads.
        if (
            url.netloc == "localune.dev"
            and request.method == "POST"
            and url.path == "/cdn-cgi/rum"
            and not url.query
        ):
            return
        if url.path.startswith("/api/"):
            problems.append(f"Unexpected request to {url.path}")
        if request.method != "GET" and url.netloc == urlsplit(base).netloc:
            problems.append(f"{request.method} {url.path}")

    page.on("request", check_request)
    page.locator(".try-now").click()
    form = page.locator(".account-form")
    expect(form.locator("input").first).to_have_value("demo")
    expect(form.locator("input[type=password]")).to_have_value("localune-demo")
    assert page.locator(".account-entry").evaluate(
        "login => login.getBoundingClientRect().width === document.documentElement.clientWidth"
    )
    form.locator("button[type=submit]").click()
    page.wait_for_url("**/#/chat")
    expect(page.locator(".shared-chat-composer textarea").last).to_have_value("")
    expect(page.locator(".tour-dialog")).not_to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    nav = page.locator(".tour-bar nav")

    def navigate(path):
        nav.locator(f'a[href="#/{path}"]').click()
        page.wait_for_url(f"**/#/{path}")

    def play(selector):
        player = page.locator(selector).last
        player.evaluate("""async media => {
            media.muted = true
            await new Promise((resolve, reject) => {
                const timer = setTimeout(() => reject(Error("Playback stalled")), 12000)
                media.ontimeupdate = () => {
                    if (media.currentTime <= 0.1) return
                    clearTimeout(timer)
                    media.ontimeupdate = null
                    media.pause()
                    resolve()
                }
                media.play().catch(reject)
            })
        }""")

    def workspace(path):
        if width <= 720:
            page.get_by_role("button", name="Expand navigation").click()
        page.locator(f'.sidebar a[href="#/{path}"]').click()
        expect(page.locator(".tour-dialog")).not_to_be_visible()

    if width > 1100:
        page.locator(".history-switch").click()
        expect(page.locator(".chat-desktop-history")).not_to_be_visible()
        page.locator(".history-switch").click()
        expect(page.locator(".chat-desktop-history")).to_be_visible()
    else:
        page.locator(".chat-mobile-history").click()
        page.locator('.chat-history-drawer a[href="#/chat/tokyo"]').first.click()
        page.wait_for_url("**/#/chat/tokyo")
    workspace("workflows")
    expect(page.locator(".workflow-card")).to_have_count(4)
    page.locator('a[href="#/chat?workflow=reference-spot"]').click()
    assert "30-second ad" in page.locator("#new-chat-message").input_value()
    workspace("video")
    page.get_by_role("button", name="Edit a film").click()
    page.get_by_label("Video clip 1: The coast in motion").click()
    expect(page.get_by_label("Source waveform with volume and fades")).to_be_visible()
    page.wait_for_function('document.querySelector("main video")?.videoWidth > 0')
    expect(page.locator(".tour-dialog")).not_to_be_visible()
    workspace("avatars")
    expect(page.get_by_placeholder("Write a short sentence for your avatar…")).to_have_value(
        "Za chwilę pokażę wam, jak powstał ten teledysk. Zaczęło się od jednego zdjęcia i kilku słów."
    )
    for mode in ("live", "talk", "video-swap", "avatars"):
        page.locator(f'.workspace-tabs a[href="#/{mode}"]').click()
        expect(page.locator(".sidebar a.active")).to_have_attribute("href", "#/avatars")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    workspace("studio")
    page.locator('.workspace-tabs a[href="#/studio/series"]').click()
    expect(page.get_by_role("button", name="New episode")).to_be_visible()
    page.locator('.workspace-tabs a[href="#/studio/projects"]').click()
    expect(page.locator('a[href="#/studio/relay"]').first).to_be_visible()
    page.locator('.workspace-tabs a[href="#/studio"]').click()
    page.locator('a[href="#/studio/materials/brass"]').first.click()
    expect(page.get_by_text("3 shots", exact=True)).to_be_visible()
    for img in page.locator('main img[src^="/assets/"]').all():
        img.evaluate("img => img.decode()")
    expect(page.locator(".tour-dialog")).not_to_be_visible()
    navigate("chat/tokyo")
    page.locator(".controller-deliverables img").evaluate("img => img.decode()")
    for path, kind in (("music", "audio"), ("film", "video"), ("ferry", "audio")):
        navigate("chat/" + path)
        play(".controller-deliverables " + kind)
    navigate("library")
    cards = page.locator(".artifact-card-inspect")
    expect(cards).to_have_count(14)
    page.locator(".library-type-tabs").get_by_text("Audio", exact=True).click()
    expect(cards).to_have_count(5)
    page.locator(".library-search-row input").fill("brass")
    expect(cards).to_have_count(1)
    cards.first.click()
    play(".artifact-preview audio")
    assert page.locator(".artifact-preview audio").evaluate(
        "audio => audio.getBoundingClientRect().right <= audio.parentElement.getBoundingClientRect().right"
    )
    navigate("chat/tokyo")
    dialog = page.locator(".tour-dialog")
    if width > 900:
        workspace("audio")
        for tab in ("Music", "Transcription", "Sound effects", "Create speech"):
            page.locator("main").get_by_role("button", name=tab, exact=True).first.click()
        workspace("video")
        page.get_by_text("Edit a film", exact=True).first.click()
        expect(page.get_by_text("Arrange clips", exact=True)).to_be_visible()
        workspace("agents")
        page.locator('a[href="#/agents/morning"]').first.click()
        expect(page.get_by_text("Definition", exact=True)).to_be_visible()
        workspace("settings")
        for tab in page.locator(".settings-navigation a").all():
            tab.click()
            expect(page.locator(".settings-content")).not_to_be_empty()
        workspace("images")
        page.locator(".creative-artifact img").first.evaluate("img => img.decode()")
        page.get_by_role("button", name="Edit this image").click()
        field = page.locator("main textarea").first
        field.fill("demo-test-input private draft")
        page.wait_for_timeout(900)
        expect(page.locator(".tour-dialog")).not_to_be_visible()
        workspace("chat")
        expect(page.locator(".tour-dialog")).not_to_be_visible()
        page.get_by_role("button", name="Send message", exact=True).wait_for()
    for key in ("Enter", "click"):
        draft = page.locator(".shared-chat-composer textarea").last
        draft.fill("demo-test-input " + key)
        expect(draft).to_have_value("demo-test-input " + key)
        if key == "Enter":
            draft.press(key)
        else:
            page.locator(".shared-chat-composer .button-primary").last.click()
        expect(dialog).to_be_visible()
        expect(dialog.locator("a")).to_have_attribute("href", prefix + "install/")
        page.keyboard.press("Escape")
        expect(dialog).not_to_be_visible()
    page.get_by_text("Sign out", exact=True).click()
    expect(form).to_be_visible()
    form.locator("button[type=submit]").click()
    page.wait_for_url("**/#/chat")
    expect(page.locator(".shared-chat-composer textarea").last).to_have_value("")
    assert not problems, problems
    page.close()
    print(f"PASS {prefix} at {width}px")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    args = parser.parse_args()
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(channel="chrome")
        try:
            for language, viewport in (("/", 1920), ("/pl/", 360), ("/pl/", 320)):
                exercise(chrome, args.url.rstrip("/"), language, viewport)
        finally:
            chrome.close()
