"""Local Linux desktop shell for the bundled interpreter and existing supervisor."""

import argparse
import fcntl
import hashlib
import json
import os
import platform
import queue
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import traceback
import webbrowser
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
READY = "AI_STATION_READY "
READY_FILE = "desktop-ready.json"
DESKTOP_PROTOCOL = 2
WSL_UPDATE_PENDING = Path("/usr/lib/ai-station-wsl-update-pending.json")
DARWIN_RUNTIME_PARENT = Path("/private/tmp")
STARTUP_STAGES = {
    "Checking and preparing your private application folder…": "retained_application",
    "Preparing the bundled application image…": "application_image",
    "Checking the local web-search component…": "search_image",
    "Waiting for Docker Desktop's local engine…": "search_engine_wait",
    "Downloading the web-search component. This only happens once…": "search_download",
    "Checking private communication and your data filesystem…": "private_bridge",
    "Checking your persistent application database…": "persistent_database",
    "Starting your local AI Station…": "application_services",
}
# Isolated packaged Python deliberately ignores ambient Python module paths.
sys.path.insert(0, str(ROOT / "scripts"))
from desktop_control import DesktopControl  # noqa: E402
from desktop_control import request as control_request  # noqa: E402
from desktop_docker_access import DockerAccessNeeded  # noqa: E402
from desktop_docker_access import continue_setup as continue_docker_setup  # noqa: E402
from desktop_docker_access import needed as docker_access_needed  # noqa: E402
from desktop_engine import select as select_engine  # noqa: E402


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(1024 * 1024):
            result.update(block)
    return result.hexdigest()


def startup_failure(error):
    """Keep a GUI startup fault inspectable without logging exception contents."""
    value = {
        "error_type": type(error).__name__,
        "frames": [
            {"file": Path(frame.filename).name, "line": frame.lineno, "function": frame.name}
            for frame in traceback.extract_tb(error.__traceback__)[-12:]
        ],
    }
    if isinstance(error, OSError) and type(error.errno) is int:
        value["errno"] = error.errno
    if isinstance(error, subprocess.CalledProcessError) and type(error.returncode) is int:
        value["return_code"] = error.returncode
    if getattr(error, "runner_readiness", None) in ("exited", "timed_out"):
        value["runner_readiness"] = error.runner_readiness
        if type(getattr(error, "returncode", None)) is int:
            value["return_code"] = error.returncode
    print(json.dumps({"desktop_startup_error": value}), file=sys.stderr, flush=True)


def require_completed_guest_update():
    try:
        WSL_UPDATE_PENDING.lstat()
    except FileNotFoundError:
        return
    raise RuntimeError("Finish or inspect the pending Windows application update before starting AI Station")


def manifest(root):
    metadata = root / "desktop-manifest.json"
    with os.fdopen(os.open(metadata, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > 8 * 1024**2:
            raise ValueError("The desktop package manifest is not a bounded regular file")
        raw = source.read(8 * 1024**2 + 1)
    if len(raw) > 8 * 1024**2:
        raise ValueError("The desktop package manifest exceeded its bound")
    value = json.loads(raw)
    if (
        not isinstance(value, dict)
        or type(value.get("schema")) is not int
        or value.get("schema") != 1
        or not isinstance(value.get("bundle_id"), str)
        or not re.fullmatch(r"[a-f0-9]{64}", value.get("bundle_id", ""))
        or not isinstance(value.get("image_id"), str)
        or not re.fullmatch(r"sha256:[a-f0-9]{64}", value.get("image_id", ""))
        or value.get("image_tag") != "ai-station:desktop-" + value["bundle_id"][:16]
        or not isinstance(value.get("files"), dict)
        or not 1 <= len(value["files"]) <= 30000
    ):
        raise ValueError("The desktop package manifest is invalid")
    for name, expected in value["files"].items():
        relative = PurePosixPath(name)
        path = root / name
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or str(relative) != name
            or "\\" in name
            or not path.resolve().is_relative_to(root.resolve())
            or not isinstance(expected, str)
            or not re.fullmatch(r"[a-f0-9]{64}", expected)
        ):
            raise ValueError("The desktop package contains an invalid file reference")
    return value


def verify(root, value):
    for name, expected in value["files"].items():
        path = root / name
        if not path.is_file() or digest(path) != expected:
            raise ValueError("A desktop package file is missing or changed: " + name)


def state_root():
    if platform.system() == "Darwin":
        parent = (Path.home() / "Library/Application Support").resolve()
        root = parent / "AI Station"
    else:
        parent = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share").expanduser().resolve()
        root = parent / "ai-station-desktop"
    if root.is_symlink():
        raise ValueError("Desktop data must not be a symlink")
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    info = root.stat()
    if info.st_uid != os.getuid() or info.st_mode & 0o022:
        raise ValueError("Desktop data must be owned by you and not writable by others")
    return root


def control_directory(root):
    """Short native-only Mac sockets; application data stays in its normal root."""
    if platform.system() != "Darwin":
        return root
    root = root.resolve(strict=True)
    identity = hashlib.sha256(os.fsencode(root)).hexdigest()
    parent = DARWIN_RUNTIME_PARENT.resolve(strict=True)
    directory = parent / f"ai-station-{os.getuid()}-{identity[:16]}"
    try:
        directory.mkdir(mode=0o700)
    except FileExistsError:
        pass
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError("Native desktop sockets require their private owned directory")
    marker = directory / "desktop-owner.json"
    expected = {"schema": 1, "uid": os.getuid(), "desktop_root_sha256": identity}
    if not marker.exists() and not marker.is_symlink():
        if any(directory.iterdir()):
            raise ValueError("Inspect unrecognized native desktop socket storage")
        fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as output:
            json.dump(expected, output, sort_keys=True)
            output.flush()
            os.fsync(output.fileno())
    fd = os.open(marker, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "r") as handle:
        info = os.fstat(handle.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_nlink != 1
            or info.st_size > 4096
            or stat.S_IMODE(info.st_mode) != 0o600
        ):
            raise ValueError("Native desktop ownership marker changed")
        if json.load(handle) != expected:
            raise ValueError("Native desktop socket storage belongs to another installation")
    return directory


def owned_folder(root, name):
    folder = root / name
    if folder.is_symlink():
        raise ValueError("Desktop storage must not cross a symlink")
    folder.mkdir(mode=0o700, exist_ok=True)
    return folder


def install_copy(root, source, value):
    if manifest(source) != value:
        raise ValueError("The selected package manifest changed before installation")
    if root.resolve().is_relative_to(source.resolve()):
        raise ValueError("Desktop data must be outside the application package")
    releases = owned_folder(root, "releases")
    target = releases / value["bundle_id"]
    if target.is_symlink():
        raise ValueError("Installed desktop code must not be a symlink")
    if target.exists():
        if manifest(target) != value:
            raise ValueError("The installed version differs from this package")
        verify(target, value)
        return target
    verify(source, value)
    temporary = Path(tempfile.mkdtemp(prefix=".install-", dir=releases))
    try:
        shutil.copytree(source, temporary, dirs_exist_ok=True, symlinks=True)
        if manifest(temporary) != value:
            raise ValueError("The selected package manifest changed while copying")
        verify(temporary, value)
        os.rename(temporary, target)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    return target


def free_port():
    for port in range(8765, 8865):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise RuntimeError("No local AI Station port is free; no other application was stopped")


def configuration(root):
    config = root / "desktop.env"
    if config.is_symlink():
        raise ValueError("Desktop configuration must not be a symlink")
    if config.exists():
        info = config.stat()
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_nlink != 1
            or info.st_mode & 0o022
        ):
            raise ValueError("Desktop configuration must remain an owned regular file")
        return config
    data = owned_folder(root, "data")
    if (data / "db").is_symlink() or (data / "db/ai-station.sqlite").exists():
        raise ValueError(
            "Existing station data needs its original configuration. It was not adopted or changed."
        )
    project = "ai-station-desktop-" + hashlib.sha256(str(root).encode()).hexdigest()[:12]
    values = {
        "AI_STATION_DATA_HOST_PATH": str(data),
        "AI_STATION_ACCESS_PROFILE": "accounts",
        "AI_STATION_PORT": str(free_port()),
        "COMPOSE_PROJECT_NAME": project,
    }
    if platform.system() == "Darwin":
        native = control_directory(root)
        runner = owned_folder(native, "runner")
        values["AI_STATION_RUNNER_SOCKET"] = str(runner / "runner.sock")
    descriptor, temporary = tempfile.mkstemp(prefix=".config-", dir=root)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            for key, value in values.items():
                handle.write(key + "=" + json.dumps(value, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, config)  # Atomic publication without replacing user configuration.
    finally:
        Path(temporary).unlink(missing_ok=True)
    return config


def prerequisites():
    if platform.system() == "Darwin":
        from macos_desktop_docker import prerequisites as native_prerequisites

        try:
            package = manifest(ROOT)
        except FileNotFoundError:
            raise RuntimeError(
                "Open the complete Mac application package; Docker routing alone cannot start AI Station"
            ) from None
        native_prerequisites(package, launch_environment())
        return
    if platform.system() != "Linux" or platform.machine().lower() not in {"amd64", "x86_64"}:
        raise RuntimeError("This desktop package is for Linux x86-64")
    if not shutil.which("docker"):
        raise RuntimeError("Install and start Docker first, then open AI Station again")
    context = os.environ.get("DOCKER_CONTEXT")
    endpoint = os.environ.get("DOCKER_HOST") if not context else None
    if not endpoint:
        result = subprocess.run(
            [
                "docker",
                "context",
                "inspect",
                *([context] if context else []),
                "--format",
                '{{(index .Endpoints "docker").Host}}',
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        endpoint = result.stdout.strip() if result.returncode == 0 else ""
    if not endpoint.startswith("unix:///"):
        raise RuntimeError("Select a local Docker engine for this workstation; remote Docker is not used")
    for command in (["docker", "compose", "version"], ["docker", "info"]):
        result = subprocess.run(command, capture_output=True, timeout=15)
        if result.returncode:
            if command == ["docker", "info"] and docker_access_needed(endpoint):
                raise DockerAccessNeeded()
            raise RuntimeError(
                "Docker and Compose must be running and accessible to your user. "
                "AI Station did not change permissions or Docker settings."
            )


def import_image(root, value, log, *, engine=None):
    engine = engine or select_engine(launch_environment())
    result = subprocess.run(
        engine.command("image", "inspect", value["image_tag"], "--format", "{{.Id}}"),
        env=engine.environment,
        capture_output=True,
        text=True,
        timeout=20,
    )
    if result.returncode == 0:
        if result.stdout.strip() != value["image_id"]:
            raise ValueError("The desktop image tag has a different identity; it was not overwritten")
        return
    archive = root / "control-plane.tar"
    if digest(archive) != value["files"]["control-plane.tar"]:
        raise ValueError("The packaged application image changed")
    with tarfile.open(archive) as source:
        info = source.getmember("manifest.json")
        if not info.isfile() or info.size > 1024 * 1024:
            raise ValueError("The packaged Docker manifest is invalid")
        manifests = json.load(source.extractfile(info))
        if (
            not isinstance(manifests, list)
            or len(manifests) != 1
            or manifests[0].get("RepoTags") != [value["image_tag"]]
        ):
            raise ValueError("The archive contains an unexpected application image")
    subprocess.run(
        engine.command("load", "--input", str(archive)),
        env=engine.environment,
        stdout=log,
        stderr=log,
        check=True,
    )
    observed = subprocess.check_output(
        engine.command("image", "inspect", value["image_tag"], "--format", "{{.Id}}"),
        env=engine.environment,
        text=True,
    ).strip()
    if observed != value["image_id"]:
        raise ValueError("The imported application image could not be verified")


def launch_environment():
    # The desktop bundle has its own configuration. Shell variables from a
    # developer's other station must not redirect its data, credentials or port.
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("AI_STATION_", "COMPOSE_", "PYTHON"))
    }
    # Explicit local diagnostics only; never propagate another station's settings.
    if os.environ.get("AI_STATION_RUNNER_STARTUP_PROFILE") == "1":
        environment["AI_STATION_RUNNER_STARTUP_PROFILE"] = "1"
    return environment


def browser_url(value):
    parsed = urlsplit(value)
    if (
        parsed.scheme != "http"
        or parsed.hostname != "127.0.0.1"
        or not parsed.port
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
    ):
        raise ValueError("The desktop supervisor returned an unexpected local address")
    fragment = parsed.fragment
    if fragment:
        if not re.fullmatch(r"/(?:setup/models)?\?setup_token=[A-Za-z0-9_-]{43}", fragment):
            raise ValueError("The desktop supervisor returned an invalid setup link")
        fragment = fragment.replace("/?", "/setup/models?", 1)
    return urlunsplit(parsed._replace(fragment=fragment))


def readiness(url, instance_id=None):
    value = {"url": browser_url(url)}
    if instance_id is not None:
        if not isinstance(instance_id, str) or not re.fullmatch(r"[a-f0-9]{32}", instance_id):
            raise ValueError("Invalid desktop readiness identity")
        value["instance_id"] = instance_id
    return value


def publish_ready(root, url, *, instance_id=None):
    """Private handoff to later desktop clicks; never an ordinary log entry."""
    value = readiness(url, instance_id)
    descriptor, temporary = tempfile.mkstemp(prefix=".desktop-ready-", dir=root)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as target:
            json.dump(value, target)
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, root / READY_FILE)
    finally:
        Path(temporary).unlink(missing_ok=True)


def ready_info(root):
    """Read only after the owning desktop process's lock is observed held."""
    try:
        descriptor = os.open(root / READY_FILE, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    with os.fdopen(descriptor, "r", encoding="utf-8") as source:
        info = os.fstat(source.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_nlink != 1
            or info.st_mode & 0o077
            or info.st_size > 4096
        ):
            raise ValueError("The desktop readiness link must remain a private owned file")
        value = json.load(source)
    if (
        not isinstance(value, dict)
        or set(value) not in ({"url"}, {"url", "instance_id"})
        or not isinstance(value["url"], str)
    ):
        raise ValueError("The desktop readiness link is invalid")
    if "instance_id" in value and value["instance_id"] is None:
        raise ValueError("Invalid desktop readiness identity")
    return readiness(value["url"], value.get("instance_id"))


def ready_url(root):
    value = ready_info(root)
    return value["url"] if value else None


def reopen(root, *, console=False):
    value = ready_info(root)
    if value is None:
        return False
    if console:
        print(READY + json.dumps(value), flush=True)
    else:
        webbrowser.open(value["url"])
    return True


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=45)
        except subprocess.TimeoutExpired:
            raise RuntimeError(
                "AI Station is still stopping. Inspect its desktop log before restarting."
            ) from None


class StartupBudget:
    """Keep native preflight from consuming the application's readiness window."""

    def __init__(self, *, native, started):
        self.native = native
        self.started = started
        self.application_started = None
        self.lock = threading.Lock()

    def observe(self, line, observed_at):
        if not self.native or len(line) > 256:
            return
        try:
            phase = json.loads(line)
        except ValueError:
            return
        if phase != {"desktop_service_stage": "starting_runner"}:
            return
        with self.lock:
            # One transition, inside the original preflight limit. Repeated,
            # late or unrelated output cannot keep extending startup.
            if self.application_started is None and self.started <= observed_at <= self.started + 180:
                self.application_started = observed_at

    @property
    def deadline(self):
        with self.lock:
            if self.application_started is None:
                return self.started + 180
            from desktop_engine import MAC_COMPOSE_WAIT_SECONDS, MAC_SETUP_CONSOLE_SECONDS

            # Bound Runner launch, three forwarded reads and console bootstrap.
            return self.application_started + MAC_COMPOSE_WAIT_SECONDS + 90 + MAC_SETUP_CONSOLE_SECONDS


def supervise(
    root,
    config,
    value,
    log,
    *,
    console=False,
    background=False,
    control=None,
    on_ready=lambda: None,
    on_ready_url=lambda url: None,
    instance_id=None,
    host_port=None,
    engine=None,
    container_gpu_status=None,
):
    instance_id = instance_id or uuid4().hex
    readiness("http://127.0.0.1:8765", instance_id)
    env = {
        **(
            engine.environment if engine is not None and engine.identity is not None else launch_environment()
        ),
        "AI_STATION_APP_IMAGE": value["image_tag"],
        "PYTHONNOUSERSITE": "1",
        "AI_STATION_DESKTOP_INSTANCE_ID": instance_id,
    }
    if host_port is not None:
        if type(host_port) is not int or not 8765 <= host_port < 8865:
            raise ValueError("Choose a local desktop port between 8765 and 8864")
        env["AI_STATION_PORT"] = str(host_port)
    if container_gpu_status is not None:
        if container_gpu_status not in {"ready", "cpu"}:
            raise ValueError("Unexpected native graphics readiness")
        env["AI_STATION_CONTAINER_GPU_READY"] = "true" if container_gpu_status == "ready" else "false"
    if control is not None and getattr(control, "updates", None) is not None:
        env["AI_STATION_DESKTOP_CONTROL_SOCKET"] = str(control.path)
    docker_handoff = []
    if engine is not None and engine.identity is not None:
        # The child re-discovers and compares both coordinates before any engine
        # operation. These are local routing coordinates, never credentials.
        docker_handoff = [
            "--docker-desktop-cli",
            engine.identity[0],
            "--docker-desktop-endpoint",
            engine.identity[1],
        ]
    budget = StartupBudget(
        native=engine is not None and engine.identity is not None,
        started=time.monotonic(),
    )
    proc = subprocess.Popen(
        [
            str(root / "python/bin/python3"),
            "-IB" if platform.system() == "Darwin" else "-I",
            str(root / "scripts/launch.py"),
            "--config",
            str(config),
            "--desktop",
            "--no-build",
            *docker_handoff,
        ],
        env=env,
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=True,
    )
    ready = queue.Queue()

    def read():
        for line in proc.stdout:
            if line.startswith('{"desktop_service_stage":'):
                budget.observe(line, time.monotonic())
            if line.startswith(READY):
                try:
                    frame = json.loads(line[len(READY) :])
                    if frame.get("instance_id") != instance_id:
                        ready.put(None)
                    else:
                        ready.put(browser_url(frame["url"]))
                except (ValueError, TypeError, KeyError, AttributeError):
                    ready.put(None)
            else:
                log.write(line)
                log.flush()
        ready.put(None)

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    stopped = control.stop_requested if control is not None else threading.Event()
    try:
        while True:
            if stopped.is_set():
                return
            try:
                url = ready.get(timeout=0.2)
                break
            except queue.Empty:
                if time.monotonic() >= budget.deadline:
                    raise RuntimeError(
                        "AI Station did not become ready; inspect the private desktop log"
                    ) from None
        if not url or proc.poll() is not None:
            raise RuntimeError("AI Station could not start; see the private desktop log")
        on_ready_url(url)
        on_ready()
        if control is not None:
            control.ready.set()
        if console:
            print(READY + json.dumps(readiness(url, instance_id)), flush=True)
        else:
            webbrowser.open(url)

        def active():
            return proc.poll() is None and not stopped.is_set()

        if not console and not background:
            graphics_options = {}
            if platform.system() == "Linux" and (root / "desktop-manifest.json").is_file():
                from desktop_gpu import enabled

                if enabled(value):
                    graphics_options["graphics"] = lambda: graphics_setup(config.parent)
            if running_window(url, active=active, **graphics_options) == "stop":
                return
        if control is not None:
            control.background.set()
        while proc.poll() is None and not stopped.wait(0.2):
            pass
    finally:
        if control is not None:
            control.stop_requested.set()
            control.ready.clear()
        stop(proc)
        reader.join(timeout=5)


def running_window(url, *, active, graphics=None):
    """Closing the native window leaves work running; Stop is always explicit."""
    if platform.system() == "Darwin":
        from macos_desktop_ui import running_window as native_running_window

        return native_running_window(ROOT, url, active=active)
    wait = threading.Event()
    while active():
        window = subprocess.Popen(
            [
                "zenity",
                "--title=AI Station",
                "--width=540",
                "--question",
                "--text=AI Station is running locally.\n\nClose this window or choose Run in background to keep your agents and generations working. Open AI Station from its desktop icon whenever you need it.\n\nStop AI Station shuts down this desktop installation; your data stays saved.",
                "--ok-label=Open AI Station",
                "--cancel-label=Run in background",
                "--extra-button=Stop AI Station",
                *(["--extra-button=Graphics setup"] if graphics is not None else []),
            ],
            stdout=subprocess.PIPE,
            text=True,
        )
        try:
            while window.poll() is None and active():
                wait.wait(0.2)
            if window.poll() is None:
                window.terminate()
            answer, _ = window.communicate(timeout=5)
        finally:
            if window.poll() is None:
                window.terminate()
                window.wait(timeout=5)
        if answer.strip() == "Stop AI Station":
            return "stop"
        if answer.strip() == "Graphics setup" and graphics is not None:
            graphics()
            continue
        if window.returncode != 0:
            return "background"
        webbrowser.open(url)
    return "ended"


def existing_controls(root):
    try:
        status = control_request(control_directory(root))
    except (FileNotFoundError, ConnectionRefusedError):
        return  # A previous development package may not expose desktop controls.
    if not status.get("background") or status.get("stopping"):
        return
    instance_id = status["instance_id"]

    def active():
        try:
            current = control_request(control_directory(root))
        except (FileNotFoundError, ConnectionRefusedError):
            return False
        return current.get("instance_id") == instance_id and not current.get("stopping")

    url = ready_url(root)
    if url is None:
        return
    options = {}
    if platform.system() == "Linux" and (ROOT / "desktop-manifest.json").is_file():
        from desktop_gpu import enabled

        if enabled(manifest(ROOT)):
            options["graphics"] = lambda: graphics_setup(root)
    if running_window(url, active=active, **options) == "stop":
        control_request(control_directory(root), "stop", instance_id=instance_id)


def dialog(*args):
    if platform.system() == "Darwin":
        from macos_desktop_ui import dialog as native_dialog

        return native_dialog(ROOT, *args)
    return subprocess.run(["zenity", "--title=AI Station", "--width=540", *args], check=False).returncode


class Preparation:
    """An indeterminate stage display, never a fabricated transfer percentage."""

    def __init__(self, console, *, heading=None, cancelable=False):
        self.proc = None
        self.native = None
        self.cancelable = cancelable
        if not console and platform.system() == "Darwin":
            from macos_desktop_ui import Preparation as NativePreparation

            self.native = NativePreparation(
                ROOT, heading=heading, **({"cancelable": True} if cancelable else {})
            )
            return
        if not console:
            self.proc = subprocess.Popen(
                ["zenity", "--progress", "--pulsate", "--no-cancel", "--title=AI Station", "--width=540"],
                stdin=subprocess.PIPE,
                text=True,
            )

    def stage(self, text):
        if text in STARTUP_STAGES:
            # Fixed phase codes are safe in native/console diagnostics. Never
            # copy arbitrary presentation text, paths or setup authority here.
            print(json.dumps({"desktop_startup_stage": STARTUP_STAGES[text]}), flush=True)
        if self.native is not None:
            if self.cancelable:
                self.native.update(
                    text,
                    cancelable=STARTUP_STAGES.get(text) in {"search_download", "search_engine_wait"},
                )
            else:
                self.native.stage(text)
            return
        if self.proc is None:
            print(text, flush=True)
        elif self.proc.poll() is None:
            try:
                self.proc.stdin.write("# " + text + "\n")
                self.proc.stdin.flush()
            except BrokenPipeError:
                pass  # Closing this display does not interrupt image import.

    def canceled(self):
        return self.native.canceled() if self.native is not None and self.cancelable else False

    def close(self):
        if self.native is not None:
            self.native.close()
            return
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=5)


def graphics_setup(root):
    """Desktop icon controls only; this never runs inside the web application."""
    from desktop_gpu import prepare

    value = manifest(ROOT)
    verify(ROOT, value)
    progress = Preparation(False)
    try:
        engine = select_engine(launch_environment())
        with (root / "desktop.log").open("a", encoding="utf-8") as log:
            progress.stage("Checking local graphics support…")
            import_image(ROOT, value, log, engine=engine)
            result = prepare(root, value, engine, before_dialog=progress.close, force=True)
        progress.close()
        if result == "ready":
            dialog(
                "--info",
                "--text=GPU access is ready. If AI Station was started in CPU mode, "
                "stop it from the desktop controls and open it again to refresh model suggestions.",
            )
    finally:
        progress.close()


def unowned_supervisor_active(root):
    """A lost desktop owner must not hide its still-live foreground supervisor."""
    path = root / "data/runtime/launcher.lock"
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return False
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
            raise ValueError("Inspect the unexpected desktop supervisor ownership file")
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        return False
    finally:
        os.close(descriptor)


def reexecute(installed, args):
    """Only startup flags cross into the verified retained payload."""
    executable = str(installed / "python/bin/python3")
    startup = [
        flag for flag, enabled in (("--console", args.console), ("--background", args.background)) if enabled
    ]
    if args.host_port is not None:
        startup += ["--host-port", str(args.host_port)]
    os.execve(
        executable,
        [
            executable,
            "-IB" if platform.system() == "Darwin" else "-I",
            str(installed / "scripts/desktop.py"),
            *startup,
        ],
        launch_environment(),
    )
    raise RuntimeError("The retained application did not start")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--console", action="store_true", help="Explicit terminal supervision instead of desktop dialogs"
    )
    parser.add_argument("--background", action="store_true", help="Run without a native status window")
    parser.add_argument(
        "--resume-update",
        action="store_true",
        help="Explicitly continue this native Linux installation's interrupted update",
    )
    parser.add_argument(
        "--install-update", type=Path, help="Install a selected native Mac application bundle"
    )
    parser.add_argument("--manage-backups", action="store_true", help="Open native Mac backup and restore")
    parser.add_argument("--host-port", type=int, help="Private desktop-parent loopback port, 8765–8864")
    parser.add_argument(
        "--package-check",
        action="store_true",
        help="Verify packaged files without starting or changing station data",
    )
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--status", action="store_true", help="Inspect this desktop installation")
    operation.add_argument("--stop", action="store_true", help="Request this desktop installation to stop")
    args = parser.parse_args()
    if args.package_check:
        if (
            args.console
            or args.background
            or args.status
            or args.stop
            or args.host_port is not None
            or args.install_update
            or args.manage_backups
            or args.resume_update
        ):
            parser.error("--package-check must be used on its own")
        value = manifest(ROOT)
        verify(ROOT, value)
        print(
            json.dumps(
                {"package_verified": True, "bundle_id": value["bundle_id"], "workloads_started": False}
            ),
            flush=True,
        )
        return
    if args.host_port is not None and (
        not args.console
        or not args.background
        or args.status
        or args.stop
        or not 8765 <= args.host_port < 8865
    ):
        parser.error("--host-port requires console background startup and a port between 8765 and 8864")
    if args.resume_update and (
        platform.system() != "Linux"
        or args.status
        or args.stop
        or args.install_update
        or args.manage_backups
        or args.host_port is not None
    ):
        parser.error("--resume-update requires native Linux update recovery on its own")
    os.umask(0o077)
    if args.manage_backups and (
        platform.system() != "Darwin"
        or args.status
        or args.stop
        or args.host_port is not None
        or args.install_update
        or args.console
    ):
        parser.error("--manage-backups requires the native Mac interface on its own")
    if args.install_update and (
        platform.system() != "Darwin" or args.status or args.stop or args.host_port is not None
    ):
        parser.error(
            "--install-update requires a native Mac update and cannot be combined with status/Stop/host-port"
        )

    if not (args.status or args.stop):
        require_completed_guest_update()

    def terminate(_signum, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, terminate)
    if not (args.console or args.status or args.stop):
        if platform.system() == "Darwin":
            from macos_desktop_ui import binary as native_interface

            native_interface(ROOT)
        elif not shutil.which("zenity"):
            raise RuntimeError("The Linux desktop package requires Zenity; console mode is also available")
    value = manifest(ROOT)
    root = state_root()
    linux_updates = False
    if platform.system() == "Linux":
        from desktop_linux_update import activation_notice
        from desktop_linux_update import active_payload as linux_active_payload
        from desktop_linux_update import enabled as linux_updates_enabled

        linux_updates = linux_updates_enabled(value)
        if args.resume_update and not linux_updates:
            raise ValueError("Native update recovery requires a supported installed Linux desktop client")
        if linux_updates and not (args.status or args.stop):
            from desktop_update_recovery import completed as update_completed
            from desktop_update_recovery import pending as pending_update
            from desktop_update_recovery import resume as resume_update

            pending_installation = pending_update(root)
            if pending_installation is not None and not update_completed(root, pending_installation):
                if pending_installation["active"]:
                    message = "AI Station is being updated. It will reopen automatically; the updater was not launched again."
                    if args.console:
                        print(message, flush=True)
                    else:
                        dialog("--info", "--text=" + message)
                    return
                selected = resume_update(root, console=args.console, approved=args.resume_update)
                if selected is not None:
                    reexecute(selected, args)
                return
            if args.resume_update and pending_installation is None:
                raise ValueError("No interrupted native update was found")
            active = linux_active_payload(root, value)
            if active is not None and active.resolve() != ROOT.resolve():
                notice = activation_notice(active, value)
                if notice:
                    if args.console:
                        print(notice, file=sys.stderr, flush=True)
                    else:
                        dialog("--warning", "--no-markup", "--text=" + notice)
                reexecute(active, args)
    if platform.system() == "Darwin" and not (args.status or args.stop):
        from desktop_update import active_payload, install_update, pending

        if args.manage_backups:
            from desktop_backup_ui import manage

            prerequisites()  # Same consumer qualification gate as ordinary startup/update.
            verify(ROOT, value)
            manage(root, start=lambda installed: reexecute(installed, args))
            return
        if args.install_update:
            prerequisites()  # The unqualified Mac consumer path remains closed.
            verify(ROOT, value)
            install_update(
                root,
                args.install_update,
                console=args.console,
                start=lambda installed: reexecute(installed, args),
            )
            return
        active = active_payload(root, value)
        if active is not None and active.resolve() != ROOT.resolve():
            reexecute(active, args)
    lock = os.open(root / "desktop.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    acquired = False
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if args.status or args.stop:
                status = control_request(control_directory(root))
                if args.stop:
                    status = control_request(
                        control_directory(root), "stop", instance_id=status["instance_id"]
                    )
                print(json.dumps({"running": True, **status}), flush=True)
                return
            if not reopen(root, console=args.console):
                message = (
                    "AI Station is still starting. Its existing progress window will open the app when ready."
                )
                if args.console:
                    print(message, flush=True)
                else:
                    dialog("--info", "--text=" + message)
            elif not (args.console or args.background):
                existing_controls(root)
            return
        acquired = True
        if args.status or args.stop:
            state = {"running": False}
            if unowned_supervisor_active(root):
                state = {"running": True, "inspection_required": True}
            print(json.dumps(state), flush=True)
            return
        # A new owner must never reuse the previous process's readiness link.
        (root / READY_FILE).unlink(missing_ok=True)
        try:
            prerequisites()
        except DockerAccessNeeded:
            if args.console:
                raise
            if not continue_docker_setup(dialog, background=args.background):
                return
        if platform.system() == "Darwin" and pending(root) is not None:
            verify(ROOT, value)
            install_update(
                root,
                None,
                console=args.console,
                start=lambda installed: reexecute(installed, args),
                owner_lock=lock,
            )
            return
        if platform.system() == "Darwin" and (root / "desktop.env").exists():
            from desktop_backup_ui import manage
            from desktop_backup_ui import pending as pending_backup
            from desktop_versions import namespace

            if pending_backup(root, namespace(root / "desktop.env")[0]) is not None:
                verify(ROOT, value)
                manage(root, start=lambda installed: reexecute(installed, args), owner_lock=lock)
                return
        if not args.console and not (root / "desktop.env").exists():
            answer = dialog(
                "--question",
                "--text=Set up your local AI Station?\n\nThe application and data stay in your private user folder. This prepares the bundled app; models are chosen afterward. Docker may download the private web-search service. No drivers or existing models are changed.",
                "--ok-label=Set up AI Station",
                "--cancel-label=Cancel",
            )
            if answer != 0:
                return
        progress = Preparation(
            args.console, **({"cancelable": True} if platform.system() == "Darwin" else {})
        )
        try:
            progress.stage("Checking and preparing your private application folder…")
            installed = install_copy(root, ROOT, value)
            config = configuration(root)
            if platform.system() == "Darwin":
                from desktop_snapshots import assert_finished
                from dotenv import dotenv_values

                assert_finished(
                    root, Path(dotenv_values(config, interpolate=False)["AI_STATION_DATA_HOST_PATH"])
                )
            if installed.resolve() != ROOT.resolve():
                progress.close()
                reexecute(installed, args)
            native_updates = None
            windows_updates = False
            if linux_updates:
                from desktop_auto_update import DesktopUpdates

                native_updates = DesktopUpdates(root, installed, value)
            elif platform.system() == "Linux":
                from desktop_windows_updates import WindowsUpdates
                from desktop_windows_updates import enabled as windows_updates_enabled

                windows_updates = windows_updates_enabled(root, value)
                if windows_updates:
                    native_updates = WindowsUpdates(root, installed, value)
            with (
                (root / "desktop.log").open("a", encoding="utf-8") as log,
                DesktopControl(
                    control_directory(root),
                    package=value if platform.system() == "Darwin" or linux_updates else None,
                    updates=native_updates,
                ) as control,
            ):
                progress.stage("Preparing the bundled application image…")
                engine = select_engine(launch_environment())
                import_image(installed, value, log, engine=engine)
                if control.stop_requested.is_set():
                    return
                graphics_status = None
                if platform.system() == "Linux":
                    from desktop_gpu import prepare

                    progress.stage("Checking local graphics support…")
                    graphics_dialog_opened = []

                    def before_graphics_dialog():
                        progress.close()
                        graphics_dialog_opened.append(True)

                    graphics_status = prepare(
                        root,
                        value,
                        engine,
                        before_dialog=before_graphics_dialog,
                        stop_requested=control.stop_requested.is_set,
                        console=args.console,
                    )
                    if graphics_status == "canceled":
                        return
                    if graphics_status == "not_applicable":
                        graphics_status = None
                    if graphics_dialog_opened:
                        progress = Preparation(args.console)
                from desktop_search import prepare as prepare_search

                if not prepare_search(
                    engine,
                    value,
                    log,
                    stage=progress.stage,
                    canceled=lambda: control.stop_requested.is_set() or progress.canceled(),
                ):
                    return
                if platform.system() == "Darwin":
                    from desktop_bridge import check as check_bridge

                    progress.stage("Checking private communication and your data filesystem…")
                    if not check_bridge(installed, root, config, value, engine, log, control):
                        return
                    from desktop_versions import begin
                    from macos_database_storage import DatabaseStorage

                    progress.stage("Checking your persistent application database…")
                    storage = DatabaseStorage(root, config, engine, value)
                    storage.prepare()
                    storage.quiescent()
                    if control.stop_requested.is_set():
                        return
                    begin(root, value, config, control.instance_id, storage=storage)
                progress.stage("Starting your local AI Station…")
                instance_id = uuid4().hex

                def on_ready_url(url):
                    if platform.system() == "Darwin":
                        from desktop_versions import ready

                        ready(root, value, config, control.instance_id)
                    elif linux_updates:
                        from desktop_linux_update import ready as linux_ready

                        linux_ready(root, value, config, control.instance_id)
                        from desktop_update_recovery import acknowledge_ready

                        acknowledge_ready(root, value)
                    elif windows_updates:
                        from desktop_windows_updates import ready as windows_ready

                        windows_ready(root, value, config, control.instance_id)
                    publish_ready(root, url, instance_id=instance_id)

                supervise(
                    installed,
                    config,
                    value,
                    log,
                    console=args.console,
                    background=args.background,
                    control=control,
                    on_ready=progress.close,
                    on_ready_url=on_ready_url,
                    instance_id=instance_id,
                    host_port=args.host_port,
                    engine=engine,
                    container_gpu_status=graphics_status,
                )
        finally:
            progress.close()
    finally:
        try:
            if acquired:
                (root / READY_FILE).unlink(missing_ok=True)
        finally:
            os.close(lock)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, queue.Empty) as error:
        if not {"--console", "--status", "--stop", "--package-check"}.intersection(sys.argv) and (
            platform.system() == "Darwin" or shutil.which("zenity")
        ):
            startup_failure(error)
            dialog("--error", "--text=" + str(error))
        else:
            raise SystemExit(str(error))
