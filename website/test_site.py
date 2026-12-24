"""Static checks for portable links, brand configuration and the gallery."""

import hashlib
import json
import re
import shutil
import tempfile
import unittest
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

if __package__:
    from . import build
else:
    import build


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links = []
        self.ids = set()
        self.headings = 0
        self.cues = []
        self.controls = []
        self.feed(path.read_text())

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if "data-start" in fields:
            self.cues.append(float(fields["data-start"]))
        if controls := fields.get("aria-controls"):
            self.controls.extend(controls.split())
        if tag == "h1":
            self.headings += 1
        if key := fields.get("id"):
            if key in self.ids:
                raise ValueError(f"Duplicate ID {key}")
            self.ids.add(key)
        if style := fields.get("style"):
            self.links.extend(re.findall(r"""url\(['"]?([^)'"]+)""", style))
        for key in ("src", "href", "poster"):
            if fields.get(key):
                self.links.append(fields[key])


class WebsiteTest(unittest.TestCase):
    def test_interactive_tour_is_optional_and_shares_assets_across_languages(self):
        with tempfile.TemporaryDirectory() as directory:
            demo = Path(directory) / "bundle"
            demo.mkdir()
            (demo / "station.svg").write_text("<svg/>")
            (demo / "index.html").write_text(
                '<html lang="en"><title>Try Localune · Interactive demo</title>'
                '<script src="/try/app.js"></script></html>'
            )
            (demo / "app.js").write_text("// sample")
            output = Path(directory) / "site"
            build.build(output)
            for prefix in ("", "pl/"):
                self.assertNotIn("try/", Page(output / prefix / "index.html").links)
            build.build(output, demo=demo)
            for lang, prefix in (("en", ""), ("pl", "pl/")):
                self.assertIn("try/", Page(output / prefix / "index.html").links)
                tour = (output / prefix / "try/index.html").read_text()
                self.assertIn(f'<html lang="{lang}">', tour)
                self.assertIn('src="/try/app.js"', tour)
                self.assertIn("/" + prefix + "try/*", (output / "_headers").read_text())
            self.assertIn("microphone=()", (output / "_headers").read_text())
            self.assertEqual((output / "try/app.js").read_text(), "// sample")
            self.assertFalse((output / "pl/try/app.js").exists())

    def test_android_distribution_matches_the_guide(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build.build(output)
            # Released desktop notes link directly to the previous APK.
            self.assertTrue((output / "assets/android/localune-0.2.0.apk").is_file())
            apk = output / "assets/android/localune-0.3.0.apk"
            digest = hashlib.sha256(apk.read_bytes()).hexdigest()
            for prefix in ("", "pl/"):
                guide = output / prefix / "install/index.html"
                self.assertIn("install/#android", Page(output / prefix / "index.html").links)
                self.assertIn("mobile-privacy", Page(guide).ids)
                self.assertIn(digest, guide.read_text())
                self.assertIn("assets/android/" + apk.name, guide.read_text())
            self.assertIn("Content-Disposition: attachment", (output / "_headers").read_text())

    def test_examples_and_install_guide_work_under_a_subpath(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "site"
            build.build(output)
            pages = {path: Page(path) for path in output.rglob("index.html")}
            gallery = output / "examples/index.html"
            self.assertIn(gallery, pages)
            self.assertIn("examples/", pages[output / "index.html"].links)
            self.assertIn("install/", pages[output / "index.html"].links)
            for path, page in pages.items():
                self.assertEqual(page.headings, 1, path)
                for link in page.links:
                    url = urlsplit(link)
                    if url.scheme or url.netloc:
                        continue
                    target = (path.parent / url.path).resolve() if url.path else path
                    if target.is_dir():
                        target /= "index.html"
                    self.assertTrue(target.is_relative_to(output) and target.is_file(), (path, link))
                    if url.fragment:
                        self.assertIn(url.fragment, pages[target].ids, link)
            for sheet in (output / "assets").glob("*.css"):
                for asset in re.findall(r'url\(["\']?([^)"\']+)', sheet.read_text()):
                    self.assertTrue((sheet.parent / asset).is_file(), asset)

    def test_business_inquiry_supports_delivery_and_static_contact_without_url_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build.build(output)
            for lang, prefix, switch in (("en", "", "../pl/business/"), ("pl", "pl/", "../../business/")):
                business = (output / prefix / "business/index.html").read_text()
                self.assertIn(f'<html lang="{lang}">', business)
                self.assertIn(f'href="{switch}"', business)
                email = json.loads((build.ROOT / "site.config.json").read_text())["business_email"]
                self.assertIn(f'href="mailto:{email}"', business)
                self.assertIn("PolyForm Noncommercial", business)
                self.assertIn("/COMMERCIAL.md", business)
                self.assertIn('href="https://www.linkedin.com/in/jacekgralak/"', business)
                self.assertIn('href="../about/"', business)
                self.assertIn("Copy message" if lang == "en" else "Skopiuj wiadomość", business)
                self.assertIn("our brand" if lang == "en" else "naszą marką", business)
                form = business.split("<form", 1)[1].split("</form>", 1)[0]
                self.assertNotIn("action=", form)
                self.assertNotIn("name=", form)
                self.assertIn('id="project"', form)
                self.assertIn('id="draft"', form)
                self.assertIn('id="reply" type="email"', form)
                self.assertIn('id="verification" hidden', form)
                self.assertIn("Send message" if lang == "en" else "Wyślij wiadomość", form)
                self.assertNotIn("gmail.com", form)
                self.assertIn('role="status"', form)

    def test_preview_does_not_send_visitors_to_draft_installers(self):
        config = json.loads((build.ROOT / "site.config.json").read_text())
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build.build(output, pages_branch="review")
            for prefix in ("", "pl"):
                for page in ("index.html", "install/index.html"):
                    markup = (output / prefix / page).read_text()
                    self.assertIn("/releases/latest", markup)
                    self.assertIn("/blob/review/docs/releases/", markup)
                    self.assertNotIn("/releases/download/", markup)
                    self.assertNotIn("/releases/tag/", markup)
                    self.assertIn("Podgląd v" if prefix else "Preview of v", markup)
            # Exercise both sides of publication without depending on the live release.
            root = output / "fixture"
            shutil.copytree(build.ROOT, root, ignore=shutil.ignore_patterns("dist"))
            with patch.object(build, "ROOT", root):
                config_file = root / "site.config.json"
                config_file.write_text(json.dumps({**config, "published_version": ""}))
                build.build(output, pages_branch=config["release_branch"])
                for prefix in ("", "pl"):
                    for page in ("index.html", "install/index.html"):
                        markup = (output / prefix / page).read_text()
                        self.assertIn("/releases/latest", markup)
                        self.assertIn(f"/blob/{config['release_branch']}/docs/releases/", markup)
                        self.assertNotIn("/releases/download/", markup)
                        self.assertNotIn("/releases/tag/", markup)
                previous = "0.1.2"
                config_file.write_text(json.dumps({**config, "published_version": previous}))
                build.build(output, pages_branch=config["release_branch"])
                for prefix in ("", "pl"):
                    for page in ("index.html", "install/index.html"):
                        markup = (output / prefix / page).read_text()
                        self.assertIn(f"/docs/releases/{previous}.md", markup)
                        for asset in ("linux-amd64.deb", "windows-x64-Setup.exe"):
                            self.assertIn(f"/releases/download/v{previous}/AI-Station-{previous}-{asset}", markup)
                        self.assertNotIn(f"/releases/download/v{config['version']}/", markup)
                        self.assertNotIn("Preview of v" if not prefix else "Podgląd v", markup)
                config_file.write_text(json.dumps({**config, "published_version": config["version"]}))
                build.build(output, pages_branch=config["release_branch"])
            published = (output / "index.html").read_text()
            self.assertIn(f"/releases/download/v{config['version']}/", published)
            self.assertNotIn("Preview of v", published)

    def test_demo_captures_match_the_recorded_files_and_viewports(self):
        manifest = json.loads((build.ROOT / "asset-provenance.json").read_text())
        captures = dict(manifest["workspaces"]["assets"])
        captures.update(
            (name, record)
            for name, record in manifest["homepage_demos"]["assets"].items()
            if name.endswith(".png")
        )
        captures.update({f"install/{name}": item for name, item in manifest["installation_guide"].items()})
        for name, record in captures.items():
            with self.subTest(name=name):
                data = (build.ROOT / "assets" / name).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), record["sha256"])
                self.assertEqual(len(data), record["size_bytes"])
                self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
                dimensions = [int.from_bytes(data[i : i + 4], "big") for i in (16, 20)]
                scale = record.get("device_scale_factor", 1)
                self.assertEqual(dimensions, [n * scale for n in record["viewport"]])

    def test_gallery_matches_recorded_artifacts(self):
        manifest = json.loads((build.ROOT / "asset-provenance.json").read_text())
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build.build(output)
            for route, base in (("examples", "../"), ("pl/examples", "../../")):
                gallery = Page(output / route / "index.html")
                for name, record in manifest["showcase"]["assets"].items():
                    with self.subTest(asset=name, route=route):
                        self.assertIn(f"{base}assets/{name}", gallery.links)
                        data = (output / "assets" / name).read_bytes()
                        self.assertEqual(len(data), record["size_bytes"])
                        self.assertEqual(hashlib.sha256(data).hexdigest(), record["sha256"])

    def test_featured_projects_have_copyable_inputs_and_shared_films(self):
        showcase = json.loads((build.ROOT / "asset-provenance.json").read_text())["showcase"]
        projects = {p["id"]: p for p in showcase["projects"]}
        self.assertEqual(len(projects), len(showcase["projects"]))
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build.build(output)
            for route in ("", "pl"):
                home = (output / route / "index.html").read_text()
                gallery = (output / route / "examples/index.html").read_text()
                signals = showcase["assets"]["showcase/little-signals.mp3"]
                self.assertIn(signals["caption"], unescape(gallery))
                self.assertIn(signals["lyrics"], unescape(gallery))
                for key, project in projects.items():
                    sheet = gallery.split(f'<details id="{key}"', 1)[1].split("</details>", 1)[0]
                    self.assertTrue(project["prompts"])
                    self.assertEqual(sheet.count('class="prompt-block"'), len(project["prompts"]))
                    for entry in project["prompts"]:
                        self.assertTrue(entry["text"].strip())
                        self.assertIn(entry["text"], unescape(sheet))
                        self.assertIn(entry["settings"], unescape(sheet))
                    for field in ("cover", "audio", "movie"):
                        if field in project:
                            self.assertIn(project[field], showcase["assets"])
                            self.assertIn(f'assets/{project[field]}"', sheet)
                for key in ("text-video-title", "optimus"):
                    self.assertIn(f'href="examples/#{key}"', home)
                    self.assertIn(projects[key]["movie"], home)
                    self.assertIn(projects[key]["cover"], home)
                for lang, name in projects["optimus"]["captions"].items():
                    self.assertIn(name, home)
                    self.assertIn(name, gallery)
                    self.assertIn(name, showcase["assets"])
                    self.assertIn(f'srclang="{lang}"', gallery)
                self.assertIn("My name is Optimus Prime.", gallery)
                self.assertNotIn("optimus-voice-reference", gallery)

    def test_replay_matches_the_recorded_podcast_run(self):
        manifest = json.loads((build.ROOT / "asset-provenance.json").read_text())
        replay = manifest["homepage_demos"]["podcast"]["replay"]
        stages = replay["milestones"]
        by_name = {item["stage"]: item for item in stages}
        self.assertEqual(by_name["tools"]["tool"], "podcast.adapt")
        self.assertEqual(by_name["handoff"]["evicted_for_run_id"], by_name["allocate"]["run_id"])
        self.assertEqual(by_name["allocate"]["gpu_indices"], by_name["return"]["gpu_indices"])
        self.assertEqual(by_name["queue"]["run_id"], by_name["allocate"]["run_id"])
        self.assertLess(by_name["queue"]["available_ram_mib"], by_name["queue"]["required_ram_mib"])
        self.assertEqual(stages[-1]["elapsed_seconds"], replay["duration_seconds"])
        offsets = [item["elapsed_seconds"] for item in stages]
        self.assertEqual(offsets, sorted(set(offsets)))
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build.build(output)
            for path in (output / "index.html", output / "pl/index.html"):
                document = path.read_text()
                for attr in ("step", "phase"):
                    self.assertEqual(
                        re.findall(rf'data-{attr}="(\w+)"', document),
                        [item["stage"] for item in stages],
                    )
                for item in stages:
                    seconds = item["elapsed_seconds"]
                    self.assertIn(
                        f'<time datetime="PT{seconds}S">{seconds // 60:02}:{seconds % 60:02}</time>',
                        document,
                    )
                self.assertIn(f"{by_name['allocate']['reserved_ram_mib'] // 1024} GiB", document)
                reload = by_name["return"]
                self.assertIn(f"{reload['ready_at_seconds'] - reload['elapsed_seconds']} s", document)
                self.assertIn('<details class="behind" id="replay">', document)
                summary = document.split('id="replay">', 1)[1].split("</summary>", 1)[0]
                self.assertNotRegex(summary, r"Qwen|GiB|llama|GPU|Fish Audio")
                self.assertIn("memory" if path.parent == output else "pamięci", summary)
                self.assertIn('href="install/#integrations"', document)
                self.assertIn('href="install/#hermes"', document)

    def test_guides_and_gallery_keep_the_selected_language(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build.build(output)
            for section in ("examples", "install"):
                pages = [output / prefix / section / "index.html" for prefix in ("", "pl")]
                self.assertEqual(Page(pages[0]).ids, Page(pages[1]).ids)
                for path, lang, switch in zip(pages, ("en", "pl"), ("pl", "en"), strict=True):
                    document = path.read_text()
                    self.assertIn(f'<html lang="{lang}">', document)
                    self.assertIn(f'hreflang="{lang}" aria-current="page"', document)
                    target = f"../pl/{section}/" if lang == "en" else f"../../{section}/"
                    self.assertIn(f'hreflang="{switch}" href="{target}"', document)
                    self.assertNotIn("{{", document)
                    if section == "install":
                        self.assertNotIn("<script", document)
                        self.assertIn('id="integrations"', document)
                        self.assertIn('id="hermes"', document)
                        self.assertIn('href="#upgrade-help"', document)
                        self.assertIn('id="upgrade-help" open', document)
                        self.assertIn("0.10.0", document)
                        self.assertIn("Quick setup → Images", document)
                        self.assertIn("Queue generate", document)
                        self.assertIn("/discussions/categories/q-a", document)
                        self.assertIn("/issues/new?template=first-run.yml", document)
                        self.assertIn("AI_STATION_INFERENCE_TOKEN", document)
                        self.assertIn("http://127.0.0.1:8765/mcp", document)
                    else:
                        self.assertIn('href="../install/"', document)
                        self.assertRegex(document, rf'srclang="{lang}"[^>]+default')
            for lang in ("", "pl"):
                home = Page(output / lang / "index.html")
                for href in ("install/", "install/#source", "examples/", "about/"):
                    self.assertIn(href, home.links)
            self.assertIn("Uruchom ze źródeł", (output / "pl/install/index.html").read_text())
            self.assertIn("Lokalne AI w akcji", (output / "pl/examples/index.html").read_text())

    def test_creator_pages_link_back_to_localized_chat(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build.build(output)
            for prefix, lang, switch in (("", "en", "../pl/about/"), ("pl", "pl", "../../about/")):
                home = (output / prefix / "index.html").read_text()
                self.assertIn("Jacek Gralak", home.split("<footer>")[1])
                preview = home.split('id="chat-preview"', 1)[1].split("</a>", 1)[0]
                self.assertIn("<img", preview)
                self.assertIn("showcase/ferry-retold.png", preview)
                about = (output / prefix / "about/index.html").read_text()
                self.assertIn(f'<html lang="{lang}">', about)
                self.assertIn("Jacek Gralak", about)
                self.assertIn('href="../#chat-preview"', about)
                self.assertIn('href="https://www.linkedin.com/in/jacekgralak/"', about)
                creator = json.loads((build.ROOT / "asset-provenance.json").read_text())["creator"]
                self.assertIn(f'assets/{creator["asset"]}"', about)
                portrait = (output / "assets" / creator["asset"]).read_bytes()
                self.assertEqual(hashlib.sha256(portrait).hexdigest(), creator["sha256"])
                self.assertNotIn("alternate", creator)
                self.assertNotIn("data-shirt", about)
                self.assertNotIn("assets/creator/black", about)
                self.assertIn(f'href="{switch}"', about)
                self.assertNotIn("{{", about)

    def test_creator_greetings_match_page_language_and_transcript(self):
        manifest = json.loads((build.ROOT / "asset-provenance.json").read_text())
        greetings = manifest["creator"]["greetings"]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build.build(output)
            for prefix, lang in (("", "en"), ("pl", "pl")):
                about = (output / prefix / "about/index.html").read_text()
                player = about.split("<video", 1)[1].split("</video>", 1)[0]
                self.assertIn("controls", player)
                self.assertIn("playsinline", player)
                self.assertNotIn("autoplay", player)
                self.assertIn(f'srclang="{lang}"', player)
                self.assertIn('kind="captions"', player)
                self.assertIn("default", player)
                self.assertIn(f'assets/creator/navy-{lang}.mp4"', player)
                self.assertIn(f'assets/creator/welcome-{lang}.vtt"', player)
                self.assertEqual(about.count("<video"), 1)
                self.assertNotIn("black", greetings[lang])
                clip = greetings[lang]["navy"]
                self.assertEqual(clip["asset"], f"creator/navy-{lang}.mp4")
                asset = output / "assets" / clip["asset"]
                self.assertEqual(asset.stat().st_size, clip["size_bytes"])
                self.assertEqual(hashlib.sha256(asset.read_bytes()).hexdigest(), clip["sha256"])
                minutes, seconds = divmod(round(clip["duration_seconds"]), 60)
                self.assertIn(f'<span class="duration">{minutes}:{seconds:02d}</span>', about)
                track = output / "assets" / "creator" / f"welcome-{lang}.vtt"
                self.assertEqual(
                    hashlib.sha256(track.read_bytes()).hexdigest(), greetings[lang]["captions_sha256"]
                )
                captions = track.read_text().strip().split("\n\n")
                self.assertEqual(captions[0], "WEBVTT")
                transcript = " ".join(cue.split("\n", 1)[1] for cue in captions[1:])
                self.assertIn(f"<p>{transcript}</p>", unescape(about))
                self.assertIn("I'm Jack" if lang == "en" else "jestem Jacek", transcript)
                self.assertIn("subscriptions" if lang == "en" else "co miesiąc płacę", transcript)
                self.assertIn(
                    "AI expert" if lang == "en" else "ekspert od sztucznej inteligencji", transcript
                )
                previous = 0.0
                for index, cue in enumerate(captions[1:], 1):
                    timing = re.fullmatch(
                        r"00:00:(\d{2}\.\d{3}) --> 00:00:(\d{2}\.\d{3})(?: line:(\d+)%)?", cue.splitlines()[0]
                    )
                    self.assertIsNotNone(timing)
                    start, end = map(float, timing.group(1, 2))
                    self.assertLessEqual(previous, start)
                    self.assertLess(start, end)
                    self.assertLessEqual(end, clip["duration_seconds"])
                    if timing[3] is not None:
                        self.assertTrue(0 <= int(timing[3]) <= 100)
                    if index == len(captions) - 2:
                        # Keep a visible beat between the last portrait and the closing line.
                        self.assertGreaterEqual(start - previous, 0.5)
                    previous = end

    def test_live_comparison_matches_the_recording(self):
        manifest = json.loads((build.ROOT / "asset-provenance.json").read_text())
        take = manifest["homepage_demos"]["live"]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build.build(output)
            for route in ("", "pl"):
                document = (output / route / "index.html").read_text()
                section = document.split('id="live"', 1)[1].split("</section>", 1)[0]
                self.assertEqual(section.count("<video"), 1)
                self.assertRegex(section, r"<video\s+controls")
                self.assertIn("showcase/live-take.mp4", section)
                self.assertIn("showcase/live-take.webp", section)
                self.assertIn(f'max="{take["frames"] - 1}"', section)
                fps = take["playback_fps"]
                for mode in ("animated_portrait", "face_swap"):
                    recording = take[mode]
                    self.assertIn(recording["reference"], section)
                self.assertIn(take["source"], section)
                self.assertIn(take["license"], section)
                rates = [fps, fps / 2, fps / 4]
                self.assertEqual(re.findall(r'<option value="([.0-9]+)"', section), list(map(str, rates)))

    def test_launch_reel_and_avatar_demos(self):
        manifest = json.loads((build.ROOT / "asset-provenance.json").read_text())["launch"]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build.build(output)
            for name, receipt in manifest["assets"].items():
                payload = (output / manifest["directory"] / name).read_bytes()
                self.assertEqual(len(payload), receipt["size_bytes"])
                self.assertEqual(hashlib.sha256(payload).hexdigest(), receipt["sha256"])
            for lang, base in (("en", ""), ("pl", "../")):
                page = output / ("pl" if lang == "pl" else "") / "index.html"
                doc = page.read_text()
                self.assertIn(f'/assets/launch/share-{lang}.jpg"', doc)
                self.assertIn('name="twitter:card" content="summary_large_image"', doc)
                trailer = doc.split('id="sample-trailer"', 1)[1].split("</video>", 1)[0]
                self.assertIn(f'<source src="{base}assets/launch/guess.mp4"', trailer)
                self.assertIn(f'poster="{base}assets/launch/guess-{lang}.webp"', trailer)
                self.assertIn('preload="none"', trailer)
                self.assertIn('href="#sample-trailer"', doc)
                self.assertIn(f'href="{base}assets/launch/guess.mp4"', trailer)
                premiere = doc.split('id="premiere"', 1)[1].split("</section>", 1)[0]
                guest = "Morgan Freeman" if lang == "en" else "Morgana Freemana"
                self.assertIn(guest, doc.split('id="sample-trailer"', 1)[1].split("</section>", 1)[0])
                self.assertNotIn('class="version"', premiere)
                self.assertNotIn("New in Localune" if lang == "en" else "Nowości w Localune", premiere)
                for label in ("FlashHead Lite", "Qwen3-TTS", "Teams", "Zoom"):
                    self.assertIn(label, premiere)
                for label in ("launch/voice-", "Jacek", "Jacka", "Gralak", "Machu Picchu"):
                    self.assertNotIn(label, premiere)
                players = [("guess", trailer, "50.812", lang == "pl")]
                for mode, name, duration in (
                    ("film", "host", "08.000"),
                    ("mic", "microphone", "05.000"),
                    ("talk", "listening", "09.920"),
                ):
                    self.assertIn(f'href="#sample-avatar-{mode}"', premiere)
                    panel = premiere.split(f'id="sample-avatar-{mode}"', 1)[1].split("</button>", 1)[0]
                    self.assertIn(f"{base}assets/launch/{name}.mp4", panel)
                    self.assertIn(f"{base}assets/launch/{name}.webp", panel)
                    self.assertTrue(panel.endswith(f"0:{round(float(duration)):02d}"))
                    players.append((name, panel, duration, lang == "pl" or mode == "talk"))
                for name, player, end, default in players:
                    self.assertEqual(player.count(" default"), int(default))
                    if default:
                        self.assertIn(f'launch/{name}-{lang}.vtt" srclang="{lang}" default', player)
                    for code in ("en", "pl"):
                        self.assertIn(f'launch/{name}-{code}.vtt" srclang="{code}"', player)
                        track = (output / "assets" / "launch" / f"{name}-{code}.vtt").read_text()
                        self.assertTrue(track.startswith("WEBVTT\n"))
                        self.assertIn(f"00:00:{end}", track)
                self.assertEqual(premiere.count('preload="none"'), 3)
                self.assertEqual(premiere.count("controls playsinline"), 3)

    def test_full_album_integrity_and_offline_links(self):
        manifest = json.loads((build.ROOT / "asset-provenance.json").read_text())
        album = manifest["homepage_demos"]["album"]
        songs = album["tracks"]
        self.assertEqual(len(songs), 12)
        self.assertEqual(sum(song["seconds"] for song in songs), 56 * 60 + 15)
        self.assertEqual(len({song["sha256"] for song in songs}), 12)
        files = {t["file"]: t for t in songs}
        files.update({"cover.webp": album["cover"], "lyrics.pdf": album["booklet"]})
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build.build(output)
            for name, metadata in files.items():
                data = (output / "assets/borrowed-morning" / name).read_bytes()
                self.assertEqual(metadata["sha256"], hashlib.sha256(data).hexdigest())
                self.assertEqual(metadata["size_bytes"], len(data))
            for route, base in [("", ""), ("pl", "../")]:
                path = output / route / "index.html"
                doc = path.read_text().split('id="album"', 1)[1].split("</article>", 1)[0]
                self.assertIn('aria-labelledby="album-name"', doc)
                self.assertIn('preload="none"', doc)
                self.assertIn("56:15", doc)
                self.assertIn(f'href="{base}assets/borrowed-morning/lyrics.pdf"', doc)
                self.assertEqual(
                    re.findall('href="([^"]+[.]mp3)"', doc),
                    [base + "assets/borrowed-morning/" + t["file"] for t in songs],
                )
                for song in songs:
                    self.assertIn(song["title"], unescape(doc))
                    self.assertRegex(song["waveform"], r"^[0-9a-f]{96}$")

    def test_homepage_media_and_languages(self):
        manifest = json.loads((build.ROOT / "asset-provenance.json").read_text())
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build.build(output)
            pages = [output / "index.html", output / "pl/index.html"]
            self.assertEqual(Page(pages[0]).ids, Page(pages[1]).ids)
            for path, lang, switch in zip(pages, ("en", "pl"), ("pl/", "../"), strict=True):
                document = path.read_text()
                self.assertIn(f'<html lang="{lang}">', document)
                word = "AI studio" if lang == "en" else "studio AI"
                self.assertIn(f"<em>{word}</em>", document)
                self.assertIn('class="home-hero"', document)
                self.assertIn("Watch the film · 51 sec" if lang == "en" else "Obejrzyj film · 51 s", document)
                section = document.split('id="orchestrator"', 1)[1].split("</section>", 1)[0]
                comparison, detail = section.split('<details class="behind"')
                hero = document.split('class="intro"', 1)[1].split("</section>", 1)[0]
                self.assertIn('href="#hardware"', hero)
                self.assertIn('id="hardware"', document)
                self.assertIn("AI or IT" if lang == "en" else "AI ani IT", hero)
                self.assertIn("gaming graphics card" if lang == "en" else "karta do gier", hero)
                self.assertIn(
                    "You decide what to create" if lang == "en" else "Ty decydujesz, co stworzyć", comparison
                )
                self.assertIn("one message" if lang == "en" else "jedna wiadomość", comparison)
                self.assertNotIn('class="goal-stage"', document)
                self.assertNotRegex(comparison, r"Qwen|GPU|Whisper|Fish Audio|MMAudio")
                for task in ("film", "podcast", "image", "song", "avatar", "data"):
                    self.assertIn(f'id="route-{task}" href="#sample-route-{task}"', comparison)
                    self.assertIn(f'id="sample-route-{task}"', comparison)
                    example = comparison.split(f'id="sample-route-{task}"', 1)[1]
                    steps = example.split('<ol class="steps">', 1)[1].split("</ol>", 1)[0]
                    self.assertEqual(steps.count("<li>"), 4)
                    self.assertEqual(steps.count("<svg"), 4)
                self.assertEqual(re.findall(r'data-language="(\w+)"', comparison), ["en", "pl", "en"])
                for asset in (
                    "ferry-retold.png",
                    "coastal-with-sound.mp4",
                    "market-chart.png",
                    "citron.webp",
                    "little-signals.mp3",
                    "studio-avatar.mp4",
                ):
                    self.assertIn(f"assets/showcase/{asset}", comparison)
                self.assertIn("assets/waves/little-signals.svg", comparison)
                self.assertIn('href="examples/#little-signals"', comparison)
                enterprise = document.split('class="enterprise"', 1)[1].split("</aside>", 1)[0]
                self.assertIn("Talk to us" if lang == "en" else "Porozmawiaj z nami", enterprise)
                self.assertNotIn("Jacek" if lang == "en" else "Jackiem", enterprise)
                footer = document.split("<footer>", 1)[1].split("</footer>", 1)[0]
                self.assertIn("© 2026 Jacek Gralak", footer)
                self.assertIn("All rights reserved" if lang == "en" else "Wszelkie prawa zastrzeżone", footer)
                self.assertIn('class="replay"', detail)
                self.assertIn(f'hreflang="{lang}" aria-current="page"', document)
                self.assertIn(f'href="{switch}"', document)
                self.assertNotIn("{{", document)
                self.assertNotIn("autoplay", document)
                self.assertEqual(document.count("data-audio-sample"), 8)
                self.assertEqual(document.count("-synthetic-en.mp3"), 10)
                self.assertEqual(document.count("<video"), 9)
                video_labels = re.findall(r'<video\b[^>]+aria-label="([^"]+)"', document)
                self.assertEqual(len(video_labels), len(set(video_labels)))
                self.assertIn("Optimus Prime", " ".join(video_labels))
                self.assertIn('href="#soundtracks"', document.split("</header>")[0])
                songs = document.split('id="soundtracks"', 1)[1].split("</section>", 1)[0]
                self.assertIn('id="album"', songs)
                self.assertNotIn("<video", songs)
                for name in ("porchlight", "blackglass"):
                    self.assertNotIn(f"showcase/{name}", document)
                self.assertNotIn('id="episode-heading"', document)
                self.assertEqual(
                    document.count(
                        'src="' + ("../" if lang == "pl" else "") + 'assets/showcase/coastal-with-sound.mp4"'
                    ),
                    1,
                )
                workspaces = document.split('id="workflows"', 1)[1].split("</section>", 1)[0]
                views = {
                    "library": "library-inspector",
                    "chat": "youtube",
                    "productions": "workflows",
                    "agent-setup": "agents",
                    "studio": "studio",
                    "avatars": "avatars",
                    "editor": "editor",
                }
                self.assertEqual(workspaces.count('class="screen"'), len(views))
                self.assertNotIn("YouTube", workspaces.split("</nav>", 1)[0])
                for tab, asset in views.items():
                    self.assertIn(f'id="{tab}" href="#sample-{tab}"', workspaces)
                    panel = workspaces.split(f'id="sample-{tab}"', 1)[1].split("</div>", 1)[0]
                    self.assertIn(f"assets/workspaces/{asset}.png", panel)
                    self.assertIn("<strong>", panel)
                self.assertNotIn("ferry-retold", workspaces)
                header = document.split("</header>")[0]
                self.assertNotIn('href="#video-swap"', header)
                self.assertIn('href="#orchestrator"', header)
                self.assertIn('href="#tools"', header)
                self.assertIn('href="business/"', header)
                self.assertIn('href="#cost"', hero)
                self.assertIn("No subscription" if lang == "en" else "Bez abonamentu", hero)
                self.assertIn("home PC" if lang == "en" else "domowy komputer", hero)
                self.assertIn(
                    "app for Windows and Ubuntu" if lang == "en" else "aplikacja na Windows i Ubuntu", hero
                )
                self.assertIn("noncommercial" if lang == "en" else "niekomercyjnych", hero)
                self.assertIn('id="cost"', document)
                self.assertNotIn("15-second", document)
                self.assertNotIn("15-sekundową", document)
                platforms = detail.split('<details id="tools"', 1)[1].split("</details>", 1)[0]
                for label in (
                    "LM Studio",
                    "Open WebUI",
                    "LocalAI",
                    "Ollama",
                    "llama.cpp",
                    "ComfyUI",
                    "KV",
                    'id="compare"',
                ):
                    self.assertIn(label, platforms)
                self.assertEqual(platforms.count('<article class="product-row">'), 6)
                self.assertNotIn("swap-demo", document)
                self.assertNotIn("enableSwap", (output / "assets/app.js").read_text())
                for render in manifest["homepage_demos"]["video_swap"]["renders"]:
                    movie = "assets/showcase/swap-" + render["name"].lower() + ".mp4"
                    self.assertNotIn(movie, document)
                live = document.split('id="live"', 1)[1].split("</section>", 1)[0]
                self.assertIn('id="video-swap"', live)
                for section, en, pl in (
                    ("premiere", "AI avatars", "Awatary AI"),
                    ("demo", "voice", "głos"),
                    ("live", "in real time", "na żywo"),
                    ("films", "film", "filmu"),
                    ("tracks", "music", "album muzyczny"),
                ):
                    heading = document.split(f'id="{section}-heading">', 1)[1].split("</h2>", 1)[0]
                    self.assertIn(f'class="feature">{en if lang == "en" else pl}<', heading)
                self.assertRegex(document, rf'srclang="{lang}"[^>]+default')
                page = Page(path)
                self.assertTrue(set(page.controls) <= page.ids)
                episode, dub = comparison.split('id="episode"', 1)[1].split('<div class="outcome">', 1)
                self.assertEqual(episode.count("<audio"), 1)
                self.assertIn('data-language="en"', episode)
                self.assertIn('lang="en" class="transcript"', episode)
                self.assertNotIn("ferry-pl", episode)
                self.assertIn('class="dub" data-audio-sample', dub)
                self.assertIn('data-language="pl"', dub)
                self.assertIn("assets/waves/ferry-pl.svg", dub)
                self.assertIn("assets/showcase/ferry-pl.mp3", dub)
                self.assertEqual(document.count('data-language="pl"'), 1)
                self.assertEqual(page.cues[0], 0)
                self.assertEqual(page.cues[-1], 22.2)
                self.assertEqual(page.cues, sorted(set(page.cues)))
                links = page.links
                current = manifest["homepage_demos"]["assets"]
                archived = manifest["homepage_demos"]["video_swap"]["archived_assets"]
                self.assertTrue(current.keys().isdisjoint(archived))
                for name, item in (current | archived).items():
                    with self.subTest(asset=name, language=lang):
                        self.assertEqual(
                            any(link.endswith(f"assets/{name}") for link in links), name in current
                        )
                        data = (output / "assets" / name).read_bytes()
                        self.assertEqual(len(data), item["size_bytes"])
                        self.assertEqual(hashlib.sha256(data).hexdigest(), item["sha256"])

    def test_display_name_changes_without_renaming_published_installers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(build.ROOT, root, dirs_exist_ok=True, ignore=shutil.ignore_patterns("dist"))
            config = json.loads((root / "site.config.json").read_text())
            previous_name = config["name"]
            config.update(
                name="Moon & Sky",
                business_email="contact@example.test",
                canonical_url="https://example.test/preview",
                repository="https://github.com/example/moon-app",
                release_branch="stable",
            )
            (root / "site.config.json").write_text(json.dumps(config))
            output = root / "dist"
            with patch.object(build, "ROOT", root):
                build.build(output)
            for route in (
                "",
                "pl/",
                "install/",
                "pl/install/",
                "examples/",
                "pl/examples/",
                "about/",
                "pl/about/",
                "business/",
                "pl/business/",
            ):
                page = (output / route / "index.html").read_text()
                self.assertIn("Moon &amp; Sky", page)
                self.assertNotIn(previous_name, page)
                self.assertIn(
                    f"<loc>{config['canonical_url']}/{route}</loc>", (output / "sitemap.xml").read_text()
                )
                if route.endswith("business/"):
                    self.assertIn('href="mailto:contact@example.test"', page)
                if route.endswith("install/"):
                    self.assertIn('id="source"', page)
                    self.assertIn('href="https://github.com/example/moon-app/tree/stable"', page)
                    self.assertIn(
                        "git clone --branch stable https://github.com/example/moon-app.git\n"
                        "cd moon-app\n./scripts/bootstrap.sh",
                        page,
                    )
                    self.assertIn("<code>./scripts/start.sh</code>", page)
                section = route.removeprefix("pl/")
                for lang, suffix in (("x-default", section), ("pl", "pl/" + section), ("en", section)):
                    self.assertIn(f'hreflang="{lang}" href="{config["canonical_url"]}/{suffix}"', page)
                if section in ("", "install/"):
                    self.assertIn(f"AI-Station-{config['version']}-linux-amd64.deb", page)


if __name__ == "__main__":
    unittest.main()
