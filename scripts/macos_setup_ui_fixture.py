"""Loopback-only UI fixture for ephemeral public Mac QA. No station or downloads."""

import http.server
import json
import mimetypes
import os
import platform
import subprocess
import threading
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
PROFILE = "llamacpp-native-darwin-x86_64-b12032-v2"
HARDWARE = {
    "host": {"system": "Darwin", "architecture": "x86_64"},
    "gpus": [],
    "memory": {"total_mib": 16384},
}
ENTRY = {
    "id": "test-q4",
    "name": "Local model fixture",
    "quantization": "Q4_K_M",
    "starter": True,
    "runtime_profile": PROFILE,
    "filename": "test.gguf",
    "file": {"size_bytes": 2497281312, "sha256": "a" * 64},
    "license": "Apache 2.0",
    "license_url": "https://example.invalid/license",
    "source_url": "https://example.invalid/model",
    "revision": "test",
    "manifest_sha256": "b" * 64,
    "model_file_id": None,
    "ready_to_try": False,
    "recommendation": {"fits": True, "reason": "Synthetic", "gpus": [], "context_size": 4096},
}


class Panel(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send(self, value, kind="application/json"):
        body = value if isinstance(value, bytes) else json.dumps(value).encode()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_session(self):
        return self.send(
            {
                "authenticated": True,
                "setup_required": False,
                "user": {
                    "id": "test",
                    "username": "fixture",
                    "display_name": "UI fixture",
                    "is_admin": True,
                    "enabled": True,
                    "mfa_enabled": False,
                    "created_at": "2026-01-01T00:00:00Z",
                },
            }
        )

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in self.server.assets:
            file = self.server.assets[path]
            return self.send(
                file.read_bytes(), mimetypes.guess_type(file.name)[0] or "application/octet-stream"
            )
        if path == "/api/auth":
            if not self.server.signed_in.is_set():
                return self.send({"authenticated": False, "setup_required": True, "user": None})
            return self.send_session()
        if path == "/api/system/hardware":
            return self.send(HARDWARE)
        if path == "/api/setup/catalog":
            return self.send(
                {"can_prepare": True, "hardware": HARDWARE, "entries": [ENTRY], "engine_profile": PROFILE}
            )
        if path == "/api/setup/runtimes":
            return self.send(
                {
                    "can_prepare": True,
                    "installation_available": True,
                    "sdk_prepared": self.server.prepared.is_set(),
                    "platform_supported": True,
                    "manifest_sha256": "c" * 64,
                    "recipe": {
                        "profile": PROFILE,
                        "inputs": [],
                        "license": "MIT",
                        "license_url": "https://example.invalid/license",
                    },
                }
            )
        if path in ("/api/setup/downloads", "/api/setup/runtimes/preparations"):
            return self.send([])
        self.send_error(404)

    def do_POST(self):
        if self.headers.get("Origin") != self.server.origin:
            return self.send_error(403)
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 < length < 2048:
            return self.send_error(400)
        data = json.loads(self.rfile.read(length))
        if not isinstance(data, dict):
            return self.send_error(400)
        if self.path == "/api/auth/setup" and not self.server.signed_in.is_set():
            if data != {"username": "QaAdmin", "password": "synthetic private desktop acceptance password"}:
                return self.send_error(400)
            self.server.signed_in.set()
            return self.send_session()
        if not self.server.signed_in.is_set() or data.get("license_accepted") is not True:
            return self.send_error(400)
        if (
            self.path == "/api/setup/runtimes"
            and data.get("profile") == PROFILE
            and data.get("manifest_sha256") == "c" * 64
            and not self.server.prepared.is_set()
        ):
            self.server.prepared.set()
        elif (
            self.path == "/api/setup/downloads"
            and self.server.prepared.is_set()
            and data.get("catalog_id") == "test-q4"
            and data.get("manifest_sha256") == "b" * 64
            and data.get("download_only") is False
        ):
            self.server.requested.set()
        else:
            return self.send_error(400)
        return self.send({"id": "fixture"})


def fixture():
    folder = ROOT / "frontend/dist"
    files = [
        folder / "index.html",
        *(folder / "assets").glob("*"),
        folder / "station.svg",
        folder / "fonts/geist-latin.woff2",
    ]
    assets = {"/" + str(p.relative_to(folder)): p for p in files if p.is_file() and p.resolve() == p}
    assets["/"] = assets["/index.html"]
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Panel)
    server.assets = assets
    server.signed_in = threading.Event()
    server.prepared = threading.Event()
    server.requested = threading.Event()
    server.origin = f"http://127.0.0.1:{server.server_port}"
    return server


def main():
    if not (
        platform.system() == "Darwin"
        and os.geteuid() != 0
        and os.environ.get("GITHUB_ACTIONS") == "true"
        and os.environ.get("GITHUB_REPOSITORY") == "localune/localune"
        and os.environ.get("GITHUB_ACTOR") == "jahu"
    ):
        raise ValueError("Requires ephemeral Mac UI workflow")
    with fixture() as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            subprocess.run(["/usr/bin/open", server.origin + "/#/setup/models"], check=True, timeout=10)
            for name, event in [
                ("testFixtureFirstSignIn", server.signed_in),
                ("testPrepareNativeEngine", server.prepared),
                ("testDownloadSelectedStarter", server.requested),
            ]:
                subprocess.run(
                    [
                        "/usr/bin/xcodebuild",
                        "test",
                        "-project",
                        "packaging/macos/acceptance/NativeAcceptance.xcodeproj",
                        "-scheme",
                        "NativeAcceptance",
                        "-only-testing:NativeAcceptanceTests/NativeGuidedAcceptanceTests/" + name,
                        "-destination",
                        "platform=macOS",
                        "-parallel-testing-enabled",
                        "NO",
                        "-derivedDataPath",
                        str(ROOT / ".native-mac/fixture"),
                        "CODE_SIGN_IDENTITY=-",
                    ],
                    check=True,
                    timeout=240,
                )
                if not event.wait(10):
                    raise RuntimeError("The page did not submit the reviewed fixture request")
        finally:
            server.shutdown()
            thread.join(5)


if __name__ == "__main__":
    main()
