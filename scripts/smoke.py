"""Opt-in Docker smoke test. Uses fake work and a disposable, owned deployment."""

import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from uuid import uuid4

import httpx

ROOT = Path(__file__).resolve().parent.parent


def browser_smoke(url: str, temporary: str):
    from playwright.sync_api import expect, sync_playwright

    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1040})
        page.on("pageerror", lambda error: errors.append(str(error)))
        with page.expect_response("**/api/system/hardware"):
            page.goto(f"{url}/#/home")
        page.get_by_role("heading", name="Station dashboard").wait_for()
        page.screenshot(path=Path(temporary) / "ai-station-dashboard.png", full_page=True)
        page.keyboard.press("Control+k")
        page.get_by_role("dialog").wait_for()
        page.locator("[cmdk-input]").fill("Runs")
        page.locator("[cmdk-item]").first.click()
        page.get_by_role("heading", name="Every run, accounted for.").wait_for()
        page.get_by_role("link", name="system.self_test", exact=False).click()
        page.get_by_text("run.completed", exact=True).wait_for()
        if os.environ.get("AI_STATION_IMAGE_SMOKE") == "1":
            page.goto(f"{url}/#/images")
            page.get_by_label("Prompt", exact=True).fill("Fake pipeline smoke; no AI model is used")
            page.screenshot(path=Path(temporary) / "ai-station-images.png", full_page=True)
            page.get_by_role("button", name="Queue generate").click()
            page.get_by_role("link", name="Open in Library").click(timeout=30000)
            page.get_by_role("heading", name="Artifact details").wait_for()
            source = page.url.rsplit("/", 1)[-1].split("?")[0]
            page.get_by_role("link", name="Edit", exact=True).click()
            page.get_by_label("Edit instruction").fill("Fake edit smoke")
            # This empty deployment has no vision checkpoint. A verified
            # edit must explain setup before submitting any work.
            expect(page.get_by_text("Localune needs a local vision model", exact=False)).to_be_visible()
            expect(page.get_by_role("button", name="Queue edit")).to_be_disabled()
            expect(page.get_by_role("button", name="Check again")).to_be_enabled()
            # Exercise the supported legacy adapter separately with the fake
            # renderer. Verify its terminal event and original Library input.
            response = page.request.post(
                url + "/api/images/runs",
                data={"mode": "img2img", "edit_prompt": "Fake edit smoke", "input_artifact_ids": [source]},
            )
            assert response.ok, response.text()
            run_id = response.json()["id"]
            page.goto(f"{url}/#/runs/{run_id}")
            page.get_by_text("run.completed", exact=True).wait_for(timeout=30000)
            output = page.request.get(url + "/api/artifacts", params={"run_id": run_id}).json()
            assert len(output) == 1 and output[0]["parent_artifact_ids"] == [source]
            page.goto(f"{url}/#/library")
            page.locator(".artifact-card").nth(1).wait_for()
            page.screenshot(path=Path(temporary) / "ai-station-library.png", full_page=True)
        for width in (1440, 390):
            page.set_viewport_size({"width": width, "height": 844})
            page.goto(f"{url}/#/talk")
            page.get_by_role("heading", name="Talk to an avatar").wait_for()
            page.locator("main input[type=file]").first.wait_for(state="attached")
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), width
        with page.expect_response("**/api/system/hardware"):
            page.goto(f"{url}/#/home")
        page.get_by_role("heading", name="Station dashboard").wait_for()
        page.get_by_role("heading", name="Needs attention", exact=False).wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.screenshot(path=Path(temporary) / "ai-station-mobile.png", full_page=True)
        assert not errors, errors
        browser.close()
    print("PASS: browser dashboard, command palette, run timeline, mobile layout, no page errors", flush=True)


def main():
    with tempfile.TemporaryDirectory(prefix="ai-station-smoke-") as temporary:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        accounts = os.environ.get("AI_STATION_ACCOUNT_SMOKE") == "1"
        env = {
            **os.environ,
            "AI_STATION_ACCESS_PROFILE": "accounts" if accounts else "operator",
            "AI_STATION_LAN_HOST": "",
            "AI_STATION_DATABASE_URL": "",
            "AI_STATION_DATA_HOST_PATH": temporary,
            "AI_STATION_RUNNER_SOCKET": str(Path(temporary) / "runtime/runner/runner.sock"),
            "AI_STATION_RUNNER_SOCKET_DIR": str(Path(temporary) / "runtime/runner"),
            "AI_STATION_PORT": str(port),
            "AI_STATION_ENABLE_TEST_EXECUTOR": "true",
            "AI_STATION_UID": str(os.getuid()),
            "AI_STATION_GID": str(os.getgid()),
            "COMPOSE_PROJECT_NAME": f"ai-station-smoke-{uuid4().hex[:8]}",
        }
        if os.environ.get("AI_STATION_IMAGE_SMOKE") == "1":
            # Deliberately replace configured photo integration for this disposable
            # deployment. This script uses Pillow only, never CUDA or AI models.
            fake = Path(temporary) / "fake_photo.py"
            fake.write_text(
                "import sys\nfrom PIL import Image\n"
                "PHOTO_SUFFIX = T2I_NEGATIVE = IDENTITY_PREFIX = ''\n"
                "def main():\n"
                "    color = '#6b5081' if sys.argv[1] == 'img2img' else '#426c57'\n"
                "    Image.new('RGB', (832, 1216), color).save(sys.argv[sys.argv.index('--out')+1])\n"
                "if __name__ == '__main__': main()\n"
            )
            env.update(AI_STATION_PHOTO_PYTHON=sys.executable, AI_STATION_PHOTO_SCRIPT=str(fake))
        dev = os.environ.get("AI_STATION_SMOKE_DEV") == "1"
        command = [str(ROOT / "scripts/start.sh"), "--no-build"]
        if dev:
            if accounts:
                raise RuntimeError("Use the production frontend for account smoke tests")
            command.append("--dev")
        log = Path(temporary) / "launcher.log"
        with log.open("x") as output:
            process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=output if accounts else None)
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=5) as client:
                deadline = time.monotonic() + 120
                while True:
                    try:
                        response = client.get("/api/health")
                        if response.status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    if process.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError("Smoke deployment failed to start")
                    time.sleep(0.5)
                assert "<title>Localune" in client.get("/").text
                if accounts:
                    from smoke_accounts import onboard

                    onboard(client, log)
                response = client.post("/api/testing/runs", json={"title": "Docker fake executor smoke"})
                response.raise_for_status()
                run_id = response.json()["id"]
                deadline = time.monotonic() + 40
                while time.monotonic() < deadline:
                    run = client.get(f"/api/runs/{run_id}").json()
                    if run["status"] == "succeeded":
                        break
                    time.sleep(0.5)
                assert run["status"] == "succeeded", run
                assert "run.completed" in client.get(f"/api/runs/{run_id}/stream").text
                assert client.get("/api/system/hardware").status_code == 200
                status = client.get("/api/system/status").json()
                assert any(w["available"] for w in status["workers"])
                assert status["scheduler"]["available"]
                if accounts:
                    from smoke_accounts import isolation

                    isolation(client, run_id)
                elif os.environ.get("AI_STATION_BROWSER_SMOKE") == "1":
                    browser_smoke(f"http://127.0.0.1:{5173 if dev else port}", temporary)
                # Restart only this disposable deployment's API container.
                subprocess.run(
                    ["docker", "compose", "-f", str(ROOT / "compose.yaml"), "restart", "ai-station"],
                    cwd=ROOT,
                    env=env,
                    check=True,
                )
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    try:
                        persisted = client.get(f"/api/runs/{run_id}")
                        if persisted.status_code == 200:
                            assert persisted.json()["status"] == "succeeded"
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.5)
                else:
                    raise RuntimeError("API did not recover after restart")
                print(
                    "PASS: UI, API, native UDS telemetry, worker, fake execution, SSE, restart persistence",
                    flush=True,
                )
        finally:
            process.send_signal(signal.SIGTERM)
            try:
                process.wait(timeout=40)
            except subprocess.TimeoutExpired:
                process.kill()
                subprocess.run(
                    ["docker", "compose", "-f", str(ROOT / "compose.yaml"), "down"],
                    cwd=ROOT,
                    env=env,
                    check=True,
                )
                raise
        assert not Path(env["AI_STATION_RUNNER_SOCKET"]).exists(), "Runner did not clean up its socket"
        remaining = subprocess.run(
            ["docker", "compose", "-f", str(ROOT / "compose.yaml"), "ps", "-aq"],
            cwd=ROOT,
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )
        assert not remaining.stdout.strip(), "Smoke containers remain"
        print("PASS: supervisor shutdown cleaned up its runner and containers", flush=True)


if __name__ == "__main__":
    main()
