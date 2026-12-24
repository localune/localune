"""One foreground supervisor for AI Station's own runner and Compose project."""

from __future__ import annotations

import argparse
import fcntl
import ipaddress
import json
import os
import re
import runpy
import signal
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

import httpx
from ai_station_runner.unix_sockets import unix_address
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
# Installed desktop Python is isolated: import only this verified bundle's
# supervisor helper, never ambient script/module search paths.
sys.path.insert(0, str(ROOT / "scripts"))
from desktop_engine import MAC_COMPOSE_WAIT_SECONDS, MAC_SETUP_CONSOLE_SECONDS  # noqa: E402
from desktop_engine import select as select_engine  # noqa: E402

# Bind-mounted application data must survive shutdown. Never pass --volumes/-v/--rmi.
COMPOSE_DOWN = ("down", "--timeout", "10")
VOLUME_WIPE_FLAGS = frozenset({"-v", "--volumes", "--rmi"})
DESKTOP_SERVICE_STAGES = frozenset(
    {
        "checking_engine",
        "checking_database",
        "checking_deployment",
        "starting_runner",
        "starting_private_connection",
        "starting_services",
        "checking_api",
        "preparing_browser_entry",
        "ready",
    }
)


class RunnerReadinessError(RuntimeError):
    def __init__(self, returncode):
        super().__init__("Host Runner did not become healthy")
        self.returncode = returncode
        self.runner_readiness = "timed_out" if returncode is None else "exited"


def runner_command(*, desktop, environment):
    return [
        sys.executable,
        *(["-IB" if sys.platform == "darwin" else "-I"] if desktop else []),
        *(["-X", "importtime"] if environment.get("AI_STATION_RUNNER_STARTUP_PROFILE") == "1" else []),
        "-m",
        "ai_station_runner.main",
    ]


def configuration(config_file: Path | None = None) -> dict[str, str]:
    load_dotenv(config_file or ROOT / ".env", override=False)
    env = dict(os.environ)
    data = Path(env.get("AI_STATION_DATA_HOST_PATH") or ROOT / "data").expanduser().resolve()
    sock = (
        Path(env.get("AI_STATION_RUNNER_SOCKET") or data / "runtime/runner/runner.sock")
        .expanduser()
        .resolve()
    )
    if sock.name != "runner.sock":
        raise RuntimeError("AI_STATION_RUNNER_SOCKET must use the filename runner.sock for Compose mapping")
    env.update(
        AI_STATION_DATA_HOST_PATH=str(data),
        AI_STATION_DATA_DIR=str(data),
        AI_STATION_RUNNER_SOCKET=str(sock),
        AI_STATION_RUNNER_SOCKET_DIR=str(sock.parent),
        AI_STATION_UID=str(os.getuid()),
        AI_STATION_GID=str(os.getgid()),
    )
    data.mkdir(parents=True, exist_ok=True)
    sock.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    return env


def runner_health(env: dict) -> bool:
    try:
        with (
            unix_address(Path(env["AI_STATION_RUNNER_SOCKET"])) as address,
            httpx.Client(
                transport=httpx.HTTPTransport(uds=address),
                base_url="http://runner",
                timeout=1,
            ) as client,
        ):
            response = client.get("/health")
            response.raise_for_status()
            body = response.json()
    except (httpx.HTTPError, ValueError):
        return False
    if body.get("data_dir") != env["AI_STATION_DATA_HOST_PATH"]:
        raise RuntimeError("The existing Host Runner uses a different data directory")
    if body.get("status") != "ok":
        return False
    # Read this checkout, not a potentially older editable package in the venv.
    expected = runpy.run_path(str(ROOT / "host-runner/ai_station_runner/source_identity.py"))[
        "SOURCE_FINGERPRINT"
    ]
    if body.get("source_fingerprint") != expected:
        raise RuntimeError(
            "The existing Host Runner source differs from this checkout or has no source identity. "
            "Inspect active Runs, then restart its owning service from this checkout. "
            "No existing Runner or workload was stopped."
        )
    return True


def data_preserving_compose_down(compose: list[str]) -> list[str]:
    command = [*compose, *COMPOSE_DOWN]
    if VOLUME_WIPE_FLAGS.intersection(command):
        raise RuntimeError("Compose shutdown must not pass --volumes, -v, or --rmi")
    return command


def ensure_recovery_finished(runtime: Path) -> None:
    native_restore = runtime / "desktop-restore-pending.json"
    if native_restore.exists() or native_restore.is_symlink():
        raise RuntimeError("Finish or abort the pending private restore before starting AI Station")
    snapshot = runtime / "desktop-snapshot-pending.json"
    if snapshot.exists() or snapshot.is_symlink():
        raise RuntimeError("Finish or cancel the pending private backup before starting AI Station")
    for name in ("desktop-upgrade-pending.json", "desktop-upgrade-dispatch-pending.json"):
        upgrade = runtime / name
        if upgrade.exists() or upgrade.is_symlink():
            raise RuntimeError(
                "Finish or abort the pending offline desktop upgrade before starting AI Station"
            )
    marker = runtime / "recovery-pending.json"
    if marker.exists() or marker.is_symlink():
        raise RuntimeError(
            "An offline database recovery is unfinished. Inspect ./scripts/restore.sh --pending, "
            "then finish or abort that recovery before starting AI Station."
        )


def stop_runner(proc: subprocess.Popen | None) -> None:
    if proc is not None and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def start_native_connection(env):
    from macos_runner_link import NativeConnection

    return NativeConnection(env).start()


def local_entry_url(
    client, run, url: str, api_url: str, *, instance_id: str = "", native_mac: bool = False
) -> str:
    """Ask only the owned container console for pending first-admin setup."""
    if instance_id:
        if not re.fullmatch(r"[a-f0-9]{32}", instance_id):
            raise RuntimeError("Invalid desktop readiness identity")
        response = client.get(api_url + "/api/health")
        response.raise_for_status()
        try:
            body = response.json()
        except ValueError:
            raise RuntimeError(
                "An unexpected local response answered. No setup link was requested."
            ) from None
        if (
            not isinstance(body, dict)
            or body.get("status") != "ok"
            or body.get("desktop_instance_id") != instance_id
        ):
            raise RuntimeError("A different local service answered. No setup link was requested or opened.")
    auth = client.get(api_url + "/api/auth")
    if auth.status_code != 200 or not auth.headers.get("content-type", "").startswith("application/json"):
        return url
    body = auth.json()
    if not isinstance(body, dict) or body.get("setup_required") is not True:
        return url
    # A URL fragment is not sent to HTTP servers or in referrers. No HTTP
    # endpoint exposes this proof, and application/agents gain no Docker API.
    return run(
        "exec",
        "-T",
        "--interactive=false",
        "ai-station",
        "python",
        "-m",
        "app.bootstrap_setup",
        "--url",
        url,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=MAC_SETUP_CONSOLE_SECONDS if native_mac else 30,
    ).stdout.strip()


def attest_native_database(config, engine, env):
    """Trusted packaged child: reattest ready storage, never create/adopt it."""
    if config is None:
        raise RuntimeError("Native desktop startup requires its explicit private configuration")
    import desktop
    import desktop_versions as versions
    from macos_database_storage import RECEIPT as STORAGE_RECEIPT
    from macos_database_storage import DatabaseStorage

    value = desktop.manifest(ROOT)
    desktop.verify(ROOT, value)
    root = config.parent
    from desktop_snapshots import assert_finished

    assert_finished(root, Path(env["AI_STATION_DATA_HOST_PATH"]))
    path = root / "database-storage" / STORAGE_RECEIPT
    if not path.exists() and not path.is_symlink():
        raise ValueError("The desktop parent must prepare persistent database storage before startup")
    data, namespace = versions.namespace(config)
    if str(data) != env["AI_STATION_DATA_HOST_PATH"]:
        raise ValueError("The child database configuration differs from its private receipt")
    current = versions.load(root)
    if (
        current["phase"] != "starting"
        or current["package"] != versions.package_identity(value)
        or current["namespace_sha256"] != namespace
        or env.get("AI_STATION_APP_IMAGE") not in (value["image_tag"], value["image_id"])
    ):
        raise ValueError("The child package/version does not match the pending desktop startup")
    owner = DatabaseStorage(root, config, engine, value)
    owner.identity()  # Ready only; never initialize partial or foreign storage.
    owner.quiescent()
    owner.prepare()  # Fixed read-only marker inspection using the verified image.
    owner.quiescent()
    # These coordinates come only from the attested owner, never ambient settings.
    env["AI_STATION_NATIVE_DATABASE_VOLUME"] = owner.record["name"]
    env["AI_STATION_APP_IMAGE"] = value["image_id"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dev", action="store_true")
    parser.add_argument("--no-build", action="store_true", help="Reuse the existing application image")
    parser.add_argument("--config", type=Path, help="Explicit local desktop installation configuration")
    parser.add_argument("--desktop", action="store_true", help="Report readiness to the local desktop parent")
    parser.add_argument("--docker-desktop-cli", help=argparse.SUPPRESS)
    parser.add_argument("--docker-desktop-endpoint", help=argparse.SUPPRESS)
    args = parser.parse_args()

    def report_stage(stage):
        if args.desktop:
            print(json.dumps({"desktop_service_stage": stage}), flush=True)

    coordinates = (args.docker_desktop_cli, args.docker_desktop_endpoint)
    if any(coordinates) and (not all(coordinates) or not args.desktop):
        raise RuntimeError("Docker Desktop handoff requires both coordinates and the desktop supervisor")
    os.chdir(ROOT)
    env = configuration(args.config) if args.config else configuration()
    report_stage("checking_engine")
    engine = select_engine(env, expected=coordinates if all(coordinates) else None)
    env = engine.environment
    if args.desktop and not env.get("AI_STATION_DESKTOP_INSTANCE_ID"):
        env["AI_STATION_DESKTOP_INSTANCE_ID"] = uuid4().hex
    if env.get("AI_STATION_LAN_HOST"):
        try:
            address = ipaddress.IPv4Address(env["AI_STATION_LAN_HOST"])
            networks = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10")
            if not any(address in ipaddress.ip_network(network) for network in networks):
                raise ValueError("not private")
        except ValueError:
            raise RuntimeError("AI_STATION_LAN_HOST must be a specific private IPv4 address") from None
    if args.dev and env.get("AI_STATION_LAN_HOST"):
        raise RuntimeError("LAN access uses the production UI; Vite development stays on loopback")
    runtime = Path(env["AI_STATION_DATA_HOST_PATH"]) / "runtime"
    runtime.mkdir(exist_ok=True)
    compose = engine.command("compose", "-f", str(ROOT / "compose.yaml"))
    if engine.identity is not None:
        if not args.desktop or not args.no_build or args.dev:
            raise RuntimeError("Native Mac startup requires the packaged desktop supervisor")
        ensure_recovery_finished(runtime)
        report_stage("checking_database")
        attest_native_database(args.config, engine, env)
        # Read-only `compose ps` needs valid interpolation before the Runner
        # starts. Zero cannot open the service; start_native_connection replaces
        # both coordinates with a fresh owned generation before `compose up`.
        env.update(
            AI_STATION_NATIVE_CONNECTION_DIR=env["AI_STATION_RUNNER_SOCKET_DIR"],
            AI_STATION_NATIVE_CONNECTION_PORT="0",
        )
        compose += ["-f", str(ROOT / "compose.macos.yaml")]
    if env.get("AI_STATION_LAN_HOST"):
        compose += ["-f", str(ROOT / "compose.lan.yaml")]
    if args.dev:
        compose += ["-f", str(ROOT / "compose.dev.yaml")]

    def run(*arguments, **kwargs):
        return subprocess.run([*compose, *arguments], env=env, check=True, **kwargs)

    with (runtime / "launcher.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("AI Station is already supervised for this data directory")
        ensure_recovery_finished(runtime)
        report_stage("checking_deployment")
        # Only a packaged Linux/WSL session with its private native receipt may
        # recover its own previous containers. A project name grants no authority.
        project_owner = None
        if args.desktop and args.no_build and args.config and not args.dev and engine.identity is None:
            if sys.platform == "linux":
                from desktop_project import DesktopProject

                project_owner = DesktopProject(
                    args.config,
                    env,
                    engine,
                    lambda: run("ps", "--all", "--quiet", capture_output=True, text=True).stdout,
                    ROOT,
                )
        existing = run("ps", "--all", "--quiet", capture_output=True, text=True).stdout
        if project_owner is not None:
            from desktop_project import container_ids

            project_owner.recover(container_ids(existing))
        elif existing.strip():
            raise RuntimeError(
                "This Compose project already has containers; inspect them before starting another supervisor"
            )
        proc = None
        connection = None
        started = False

        def shutdown(_signum, _frame):
            raise KeyboardInterrupt

        signal.signal(signal.SIGTERM, shutdown)
        signal.signal(signal.SIGINT, shutdown)
        try:
            runner_health(env)
            if not args.no_build:
                # One shared image; Docker build works even when the optional
                # buildx plugin is absent from a workstation's Compose install.
                subprocess.run(
                    engine.command(
                        "build", "-t", env.get("AI_STATION_APP_IMAGE", "ai-station:local"), str(ROOT)
                    ),
                    env=env,
                    check=True,
                )
            # Building can take minutes; the preflight Runner may have exited
            # or been replaced. Recheck before reusing it.
            report_stage("starting_runner")
            if not runner_health(env):
                proc = subprocess.Popen(
                    runner_command(desktop=args.desktop, environment=env),
                    env=env,
                )
                deadline = time.monotonic() + 20
                while not runner_health(env):
                    if proc.poll() is not None or time.monotonic() > deadline:
                        raise RunnerReadinessError(proc.returncode)
                    time.sleep(0.2)
            if engine.identity is not None:
                report_stage("starting_private_connection")
                connection = start_native_connection(env)
            started = True
            report_stage("starting_services")
            run(
                "up",
                "--no-build",
                *(["--pull", "never"] if args.desktop or engine.identity is not None else []),
                "--detach",
                "--wait",
                "--wait-timeout",
                str(MAC_COMPOSE_WAIT_SECONDS) if engine.identity is not None else "120",
            )
            if project_owner is not None:
                project_owner.capture()
            port = "5173" if args.dev else env.get("AI_STATION_PORT", "8765")
            url = f"http://127.0.0.1:{port}"
            # Compose checks inside the VM. The first request on the Mac
            # additionally traverses Docker Desktop's new forwarded port.
            timeout = 15 if engine.identity is not None else 3
            with httpx.Client(timeout=timeout, trust_env=False, follow_redirects=False) as client:
                report_stage("checking_api")
                client.get(url).raise_for_status()
                api_url = f"http://127.0.0.1:{env.get('AI_STATION_PORT', '8765')}"
                report_stage("preparing_browser_entry")
                url = local_entry_url(
                    client,
                    run,
                    url,
                    api_url,
                    instance_id=env.get("AI_STATION_DESKTOP_INSTANCE_ID", ""),
                    native_mac=engine.identity is not None,
                )
            if args.desktop:
                report_stage("ready")
                # Private pipe to the owning desktop process. The parent consumes
                # this setup authority without persisting it in ordinary logs.
                print(
                    "AI_STATION_READY "
                    + json.dumps({"url": url, "instance_id": env["AI_STATION_DESKTOP_INSTANCE_ID"]}),
                    flush=True,
                )
            else:
                print(f"\nAI Station is ready: {url}\nPress Ctrl+C to stop this deployment.\n", flush=True)
            if env.get("AI_STATION_LAN_HOST"):
                print(f"Private LAN: http://{env['AI_STATION_LAN_HOST']}:{port}", flush=True)
            while True:
                if connection is not None:
                    connection.check()
                if proc is not None and proc.poll() is not None:
                    raise RuntimeError("Host Runner exited unexpectedly")
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nStopping AI Station…", flush=True)
        finally:
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            cleaned = not started
            try:
                if started:
                    subprocess.run(data_preserving_compose_down(compose), env=env, check=True)
                    cleaned = True
                    if project_owner is not None:
                        project_owner.clear()
            finally:
                try:
                    if connection is not None:
                        connection.close(remove_credentials=cleaned)
                finally:
                    stop_runner(proc)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, subprocess.SubprocessError, httpx.HTTPError) as error:
        if "--desktop" in sys.argv:
            from desktop import startup_failure

            startup_failure(error)
        raise SystemExit(str(error))
