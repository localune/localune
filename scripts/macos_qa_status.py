"""Bounded stage evidence survives loss of a disposable hosted Mac's job log."""

import json
import os
import re
import subprocess
import sys
import time

PREREQUISITE_STAGES = {
    "hypervisor",
    "download_desktop",
    "verify_desktop",
    "mount_desktop",
    "verify_desktop_signature",
    "install_desktop",
    "start_desktop",
    "waiting_for_linux_engine",
    "desktop_engine_ready",
}


def publish_prerequisite(stage):
    if stage not in PREREQUISITE_STAGES:
        raise ValueError("Unknown fixed Mac prerequisite stage")
    Status(os.environ.get("GITHUB_SHA", "")).post("pending", "Prerequisite: " + stage)


class Status:
    def __init__(self, head):
        run = os.environ.get("GITHUB_RUN_ID", "")
        if (
            os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("GITHUB_REPOSITORY") != "localune/localune"
            or os.environ.get("GITHUB_ACTOR") != "jahu"
            or not os.environ.get("GH_TOKEN")
            or not re.fullmatch(r"[a-f0-9]{40}", head)
            or not re.fullmatch(r"[0-9]{1,24}", run)
        ):
            raise ValueError("Stage publication requires the explicit owner-dispatched QA job")
        self.head = head
        self.context = "qa/macos-consumer/" + run
        self.url = "https://github.com/localune/localune/actions/runs/" + run
        self.environment = {key: os.environ[key] for key in ("HOME", "PATH", "GH_TOKEN") if key in os.environ}

    def post(self, state, description):
        if state not in {"pending", "success", "failure", "error"}:
            raise ValueError("Unknown stage status")
        payload = {
            "state": state,
            "context": self.context,
            "target_url": self.url,
            "description": description[:140],
        }
        for attempt in range(3):
            try:
                result = subprocess.run(
                    [
                        "gh",
                        "api",
                        "--method",
                        "POST",
                        "repos/localune/localune/statuses/" + self.head,
                        "--input",
                        "-",
                    ],
                    input=json.dumps(payload).encode(),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    env=self.environment,
                    timeout=5,
                    check=False,
                )
                if result.returncode == 0:
                    return True
            except (OSError, subprocess.TimeoutExpired):
                pass  # Diagnostics must not replace the actual package outcome.
            if attempt < 2:
                time.sleep(0.5)
        print(
            "::warning title=Mac QA status::Stage publication unavailable; "
            "the actual experiment and job log remain authoritative",
            flush=True,
        )
        return False


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise ValueError("Choose one fixed Mac prerequisite stage")
    publish_prerequisite(sys.argv[1])
