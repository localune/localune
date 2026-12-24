"""Opt-in Chromium regression check for static hosts that return whole media files."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit

from build import build
from playwright.sync_api import sync_playwright


def verify_contact(browser, site, prefix):
    """Exercise production delivery without contacting Cloudflare or sending real mail."""
    page = browser.new_page(viewport={"width": 390, "height": 850})
    posted = []
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))

    def respond(route):
        url = urlsplit(route.request.url)
        if url.hostname == "challenges.cloudflare.com":
            route.fulfill(
                content_type="application/javascript",
                body="""window.turnstile = {
                    render(el, options) {
                        this.options = options;
                        window.solve = () => options.callback('proof');
                        return 'widget';
                    },
                    reset() { this.options['expired-callback'](); }
                };""",
            )
            return
        if url.hostname != "localune.dev":
            route.abort()
            return
        if url.path == "/api/business":
            if route.request.method == "GET":
                route.fulfill(json={"sitekey": "public"})
            else:
                posted.append(route.request.post_data_json)
                ok = len(posted) == 2
                route.fulfill(status=200 if ok else 503, json={"ok": ok})
            return
        path = (site / url.path.lstrip("/")).resolve()
        if path.is_dir():
            path /= "index.html"
        if path.is_relative_to(site) and path.is_file():
            route.fulfill(path=path)
        else:
            route.abort()

    page.route("**/*", respond)
    page.goto(f"https://localune.dev/{prefix}business/")
    page.locator("#reply").wait_for(state="visible")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#topic").select_option(index=1)
    page.locator("#company").fill("Demo")
    page.locator("#project").fill("A private test")
    button = page.locator("#brief .button")
    button.click()
    assert not posted
    page.locator("#reply").fill("reply@example.com")
    button.click()
    assert not posted
    for status in ("failed", "sent"):
        page.evaluate("window.solve()")
        button.click()
        page.wait_for_function(
            "(state) => document.querySelector('.status').textContent === document.querySelector('#brief').dataset[state]",
            arg=status,
        )
        expected = "A private test" if status == "failed" else ""
        assert page.locator("#project").input_value() == expected
    assert (
        posted
        == [dict(topic=1, company="Demo", project="A private test", email="reply@example.com", token="proof")]
        * 2
    )
    assert not errors, errors
    page.close()


def verify(site: Path, channel: str | None):
    def respond(route):
        url = urlsplit(route.request.url)
        path = (site / url.path.lstrip("/")).resolve()
        if url.hostname != "preview.invalid" or not path.is_relative_to(site):
            route.abort()
            return
        if path.is_dir():
            path /= "index.html"
        # Deliberately ignore Range, as on the public Pages deployment.
        route.fulfill(status=200, path=path)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=channel, args=["--mute-audio"])
        for lang, prefix in [("en", ""), ("pl", "pl/")]:
            verify_contact(browser, site, prefix)
            page = browser.new_page(reduced_motion="reduce")
            page.route("**/*", respond)
            page.goto("https://preview.invalid/" + prefix)
            page.evaluate("document.fonts.ready")
            for width, height in ((320, 640), (390, 844), (1280, 720)):
                page.set_viewport_size({"width": width, "height": height})
                assert page.locator("#sample-trailer .play").evaluate(
                    """button => {
                        const play = button.getBoundingClientRect();
                        const frame = button.closest('.frame').getBoundingClientRect();
                        return play.width >= 76 && play.top >= 0 && play.bottom <= innerHeight &&
                            Math.abs(play.left + play.right - frame.left - frame.right) < 4 &&
                            Math.abs(play.top + play.bottom - frame.top - frame.bottom) < 4;
                    }"""
                ), (lang, width, height)
                assert page.locator("h2 .feature").evaluate_all(
                    """labels => labels.length === 5 && labels.every(label => {
                        const h = label.parentElement;
                        const rect = label.getBoundingClientRect();
                        return h.scrollWidth <= h.clientWidth + 1 &&
                            rect.left >= 0 && rect.right <= innerWidth;
                    })"""
                )
            page.set_viewport_size({"width": 390, "height": 844})
            page.locator("#sample-library .screen").click()
            page.wait_for_function(
                """() => {
                    const image = document.querySelector('dialog[open] .tour-image');
                    return image && image.scrollWidth > 2 * image.clientWidth;
                }"""
            )
            page.locator("dialog[open] img").evaluate("img => img.decode()")
            viewport = page.locator(".tour-image")
            assert viewport.evaluate(
                "el => Math.abs(el.scrollLeft * 2 - el.scrollWidth + el.clientWidth) < 3"
            )
            viewport.evaluate("el => el.scrollTo(0, 0)")
            assert viewport.evaluate("el => el.scrollLeft === 0")
            page.keyboard.press("Escape")
            page.set_viewport_size({"width": 1280, "height": 800})
            page.locator(".offer").click()
            assert page.locator("#cost").evaluate("panel => panel.open")
            page.locator(".start-link").click()
            assert page.locator("#install .downloads").is_visible()
            page.keyboard.press("Escape")
            page.locator('#links a[href="#tools"]').click()
            assert page.locator(".product-row:visible").count() == 7
            page.locator("#tools summary").click()
            assert page.locator(".workspace:visible").get_attribute("id") == "sample-library"
            page.locator("#sample-library .screen").click()
            assert page.locator("dialog[open] img").get_attribute("src").endswith("library-inspector.png")
            page.keyboard.press("Escape")
            page.locator("#library").focus()
            for view in ("chat", "productions", "agent-setup", "studio", "avatars", "editor", "library"):
                page.keyboard.press("ArrowRight")
                assert page.locator(".workspace:visible").get_attribute("id") == f"sample-{view}"
                panel = page.locator(f"#sample-{view} .screen")
                panel.click()
                picture = page.locator("dialog[open] img")
                picture.evaluate("img => img.decode()")
                assert picture.evaluate("img => img.src") == panel.evaluate("link => link.href")
                page.keyboard.press("Escape")
                page.locator(f"#{view}").focus()
            page.evaluate("location.hash = 'sample-youtube'")
            page.locator("#sample-chat:visible").wait_for()
            for view in ("agent-setup", "studio"):
                page.locator("#links .platform summary").click()
                page.locator(f'#links a[href="#sample-{view}"]').click()
                page.locator(f"#sample-{view}:visible").wait_for()
            page.evaluate("location.hash = 'integrations'")
            page.locator("#integrations article").first.wait_for(state="visible")
            assert page.locator("#integrations article:visible").count() == 3
            page.locator("#integrations summary").click()
            routes = page.locator("#orchestrator")
            assert routes.locator(".route:visible").count() == 1
            assert not routes.locator("#replay").evaluate("d => d.open")
            routes.locator("#episode .voice-toggle").click()
            page.wait_for_function("document.querySelector('#episode audio').currentTime > 0")
            dub = routes.locator("#sample-route-podcast .dub")
            dub.locator(".voice-toggle").click()
            page.wait_for_function("document.querySelector('.dub audio').currentTime > 0")
            assert page.locator("#episode audio").evaluate("a => a.paused")
            dub.locator(".music-seek").evaluate(
                "input => { input.value = 0.5; input.dispatchEvent(new Event('input')); }"
            )
            page.wait_for_function(
                """() => {
                    const a = document.querySelector('.dub audio');
                    return !a.seeking && !a.paused && a.currentTime >= a.duration / 2;
                }"""
            )
            routes.locator("#route-podcast").press("ArrowRight")
            assert dub.locator("audio").evaluate("a => a.paused")
            assert page.locator("#episode audio").evaluate("a => a.paused")
            assert not routes.locator("#replay").is_visible()
            routes.locator("#sample-route-film .play").click()
            page.wait_for_function("document.querySelector('#sample-route-film video').currentTime > 0")
            routes.locator("#route-image").click()
            assert routes.locator("#sample-route-film video").evaluate("v => v.paused")
            routes.locator(".product-shot").click()
            assert page.locator("dialog[open] img").get_attribute("src").endswith("citron.webp")
            page.keyboard.press("Escape")
            routes.locator("#route-song").click()
            routes.locator(".single .voice-toggle").click()
            page.wait_for_function("document.querySelector('.single audio').currentTime > 0")
            routes.locator("#route-avatar").click()
            assert routes.locator(".single audio").evaluate("a => a.paused")
            routes.locator("#sample-route-avatar .play").click()
            page.wait_for_function(
                """lang => {
                    const v = document.querySelector('#sample-route-avatar video');
                    const track = Array.from(v.textTracks).find(t => t.language === lang);
                    return v.currentTime > 0 && track.mode === 'showing' && track.cues?.length > 0;
                }""",
                arg=lang,
            )
            routes.locator("#route-data").click()
            assert routes.locator("#sample-route-avatar video").evaluate("v => v.paused")
            routes.locator(".chart-result").click()
            assert page.locator("dialog[open] img").get_attribute("src").endswith("market-chart.png")
            page.keyboard.press("Escape")
            page.evaluate("location.hash = 'chat-preview'")
            routes.locator("#chat-preview").click()
            assert page.locator("dialog[open] img").get_attribute("src").endswith("ferry-retold.png")
            page.keyboard.press("Escape")
            routes.locator("#route-film").click()
            page.evaluate("location.hash = 'replay'")
            routes.locator(".replay-button").click()
            assert routes.locator(".replay").get_attribute("data-active") == "plan"
            routes.locator('[data-step="allocate"] button').click()
            assert routes.locator('[data-phase="allocate"]').is_visible()
            routes.locator("#replay summary").click()
            page.locator(".watch").click()
            page.wait_for_function(
                """lang => {
                    const v = document.querySelector('#sample-trailer video');
                    const pl = Array.from(v.textTracks).find(t => t.language === 'pl');
                    return v.currentSrc.endsWith('/assets/launch/guess.mp4') &&
                        !v.paused && v.currentTime > 0 && Math.abs(v.duration - 50.8125) < 0.05 &&
                        (lang === 'pl' ? pl.mode === 'showing' && pl.cues?.length > 20 :
                            pl.mode === 'disabled');
                }""",
                arg=lang,
                timeout=15000,
            )
            page.locator(".open-host").click()
            for mode, duration in (("film", 8), ("mic", 5), ("talk", 9.92)):
                page.locator(f"#avatar-{mode}").click()
                page.locator(f"#sample-avatar-{mode} .play").click()
                page.wait_for_function(
                    """([mode, duration, lang]) => {
                        const v = document.querySelector('#sample-avatar-' + mode + ' video');
                        const pl = Array.from(v.textTracks).find(t => t.language === 'pl');
                        return document.querySelector('#sample-trailer video').paused &&
                            v.currentTime > 0 && Math.abs(v.duration - duration) < 0.05 &&
                            (lang === 'pl' ? pl.mode === 'showing' && pl.cues?.length > 1 :
                                pl.mode === 'disabled');
                    }""",
                    arg=[mode, duration, lang],
                    timeout=10000,
                )
            for width, ratio, view in ((1440, 1, "all"), (700, 1.5, "swap"), (701, 1, "all")):
                page.set_viewport_size({"width": width, "height": 900})
                page.wait_for_function(
                    """([ratio, view]) => {
                        const stage = document.querySelector('#live-stage');
                        const frame = stage.querySelector('video').getBoundingClientRect();
                        const selected = document.querySelector('#live button[aria-pressed="true"]');
                        return selected?.dataset.view === view &&
                            Math.abs(frame.width - stage.clientWidth * ratio) < 1 &&
                            Math.abs(frame.width - 3 * frame.height) < 1 &&
                            Math.abs(frame.right - stage.getBoundingClientRect().right) < 1;
                    }""",
                    arg=[ratio, view],
                    timeout=5000,
                )
                if view == "swap":
                    page.locator('#live button[data-view="portrait"]').click()
                    assert page.locator("#live").get_attribute("data-view") == "portrait"
                    page.locator('#live button[data-view="swap"]').click()
                    assert page.locator("#live").get_attribute("data-view") == "swap"
            album = page.locator("#album")
            audio = album.locator("audio")
            assert audio.evaluate("a => a.networkState === a.NETWORK_IDLE || !a.currentSrc")
            assert album.locator(".album-list a").count() == 12
            album.locator(".album-toggle").click()
            page.wait_for_function("document.querySelector('#album audio').currentTime > 0")
            album.locator(".album-toggle").click()
            assert audio.evaluate("a => a.paused")
            seek = album.locator("input")
            seek.press("Home")
            seek.press("ArrowRight")
            page.wait_for_function("document.querySelector('#album audio').currentTime >= 1")
            assert audio.evaluate("a => a.paused")
            album.locator(".album-toggle").click()
            seek.press("End")
            page.wait_for_function(
                """() => document.querySelector('#album-current').textContent === 'Brass Key'
                    && document.querySelector('#album audio').currentTime > 0"""
            )
            assert album.locator(".album-download").get_attribute("href").endswith("02.mp3")
            album.locator(".album-prev").click()
            assert album.locator("#album-current").text_content() == "Save Me a Seat"
            album.locator(".album-next").click()
            album.locator(".album-list a").last.click()
            assert album.locator("#album-current").text_content() == "Borrowed Morning"
            page.wait_for_function("document.querySelector('#album audio').currentTime > 0")
            page.evaluate("window.scrollTo(0,0)")
            album.locator(".album-mini button").click(timeout=5000)
            assert audio.evaluate("a => a.paused")
            # Exercise an immediate seek before the asynchronous play event fires.
            album.evaluate(
                """panel => {
                    panel.querySelector('.album-toggle').click();
                    const input = panel.querySelector('input');
                    input.value = input.max;
                    input.dispatchEvent(new Event('input'));
                    input.dispatchEvent(new Event('change'));
                }"""
            )
            page.wait_for_function("document.querySelector('#album audio').ended", timeout=10000)
            assert album.locator("#album-current").text_content() == "Borrowed Morning"
            album.locator(".album-toggle").click()
            page.wait_for_function("!document.querySelector('#album audio').paused")
            page.evaluate("location.hash = 'episode'")
            page.locator(".transcripts summary").click()
            page.locator('.transcript[lang="en"] button').last.click()
            page.wait_for_function(
                """() => {
                    const a = document.querySelector('#episode audio[data-language="en"]');
                    return !a.paused && a.currentTime >= 22.2;
                }""",
                timeout=10000,
            )
            assert audio.evaluate("a => a.paused")
            assert page.evaluate(
                """() => [...document.querySelectorAll('.double .byline')].every(
                    node => getComputedStyle(node).color === getComputedStyle(node.parentNode).color
                )"""
            )
            page.goto(f"https://preview.invalid/{prefix}examples/#optimus")
            page.locator("dialog[open] video").evaluate("v => v.play()")
            page.wait_for_function(
                """lang => {
                    const v = document.querySelector('dialog video');
                    const track = Array.from(v.textTracks).find(t => t.language === lang);
                    return v.currentTime > 0 && track.mode === 'showing' && track.cues?.length >= 3;
                }""",
                arg=lang,
                timeout=10000,
            )
            page.keyboard.press("Escape")
            page.wait_for_function("document.querySelector('#optimus video')?.paused")
            page.locator('[data-kind="music"]').click()
            assert page.locator(".project:visible").count() == 4
            for name in ("porchlight", "blackglass"):
                page.locator(f"#{name} summary").click()
                player = page.locator("dialog video")
                player.evaluate("v => v.play()")
                page.wait_for_function("document.querySelector('dialog video').currentTime > 0")
                assert player.evaluate("v => v.currentSrc").endswith(f"{name}.mp4")
                assert page.locator("dialog .prompt-block").count() == 2
                page.keyboard.press("Escape")
                page.wait_for_function(f"document.querySelector('#{name} video')?.paused")
            page.locator("#orbit summary").click()
            page.locator("dialog audio").evaluate("a => a.play()")
            page.wait_for_function("document.querySelector('dialog audio').currentTime > 0")
            page.locator("dialog form button").click()
            page.wait_for_function("document.querySelector('#orbit audio')?.paused")
            page.goto(f"https://preview.invalid/{prefix}examples/#little-signals")
            page.locator("#little-signals .music-lyrics").wait_for(state="visible")
            page.goto(f"https://preview.invalid/{prefix}examples/#workflow-title")
            page.locator("#workflow-title").wait_for(state="visible")
            page.goto(f"https://preview.invalid/{prefix}about/")
            cover = page.locator(".bring-to-life")
            video = page.locator("#welcome")
            assert video.evaluate("v => v.paused && v.preload === 'none'")
            cover.click()
            page.wait_for_function(
                """() => {
                    const v = document.querySelector('#welcome');
                    return v.currentTime > 0 && v.seekable.length && v.seekable.end(0) >= v.duration - 0.1;
                }"""
            )
            video.evaluate("v => { v.pause(); v.currentTime = v.duration - 0.4; }")
            page.wait_for_function(
                """() => {
                    const v = document.querySelector('#welcome');
                    return !v.seeking && Math.abs(v.currentTime - (v.duration - 0.4)) < 0.1;
                }"""
            )
            video.evaluate("v => v.play()")
            cover.wait_for(state="visible", timeout=5000)
            cover.click()
            page.wait_for_function(
                "() => { const v = document.querySelector('#welcome'); return !v.paused && v.currentTime > 0 && v.currentTime < 2; }"
            )
            page.goto(f"https://preview.invalid/{prefix}business/")
            page.evaluate(
                """() => Object.defineProperty(navigator, 'clipboard', {
                    value: {writeText: async text => {
                        if (window.denied) throw Error('blocked');
                        window.copied = text;
                    }}
                })"""
            )
            page.locator("#topic").select_option(index=1)
            page.locator("#company").fill("Demo")
            page.locator("#project").fill("Private test draft")
            # Inspect the draft without launching an external mail client.
            page.evaluate(
                """() => {
                    const click = HTMLAnchorElement.prototype.click;
                    HTMLAnchorElement.prototype.click = function () {
                        if (this.protocol === 'mailto:') window.draftURL = this.href;
                        else click.call(this);
                    };
                }"""
            )
            page.locator("#brief .button").click()
            mail = urlsplit(page.evaluate("window.draftURL"))
            assert mail.scheme == "mailto" and mail.path == page.locator(".address").inner_text()
            fields = parse_qs(mail.query)
            assert set(fields) == {"subject", "body"}
            assert "Private test draft" in fields["body"][0]
            copy = page.locator("#brief .copy")
            copy.click()
            assert "Demo" in page.evaluate("window.copied")
            page.evaluate("window.denied = true")
            page.locator("#company").fill("")
            copy.click()
            draft = page.locator("#draft")
            assert draft.is_visible() and "Private test draft" in draft.input_value()
            assert "Demo" not in draft.input_value()
            page.close()
            print(
                f"PASS {lang} navigation, trailer, avatars, Live, album, transcript jumps, gallery, About and business form"
            )
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", help="Use an installed browser such as chrome")
    with TemporaryDirectory() as folder:
        site = Path(folder).resolve()
        build(site)
        verify(site, parser.parse_args().channel)
