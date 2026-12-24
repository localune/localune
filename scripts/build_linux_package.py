"""Build a private Linux desktop bundle/deb; no models or workstation config."""

import argparse
import ast
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import tomllib
import urllib.request
from pathlib import Path

from desktop import DESKTOP_PROTOCOL, digest
from windows_gpu_bundle import RECIPE as WINDOWS_GPU_RECIPE
from windows_gpu_bundle import prepare as prepare_windows_gpu
from windows_gpu_bundle import verify as verify_windows_gpu

ROOT = Path(__file__).resolve().parent.parent
PYTHON_URL = "https://github.com/astral-sh/python-build-standalone/releases/download/20260901/cpython-3.12.14%2B20260901-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz"
PYTHON_SHA256 = "72748da13197c1fb161e3afeef20a6a385ff24f2165e6e2758e47008e7faba4c"
SOURCE = (
    "host-runner/ai_station_runner",
    "scripts/launch.py",
    "scripts/desktop.py",
    "scripts/macos_desktop_ui.py",
    "scripts/desktop_control.py",
    "scripts/desktop_versions.py",
    "scripts/desktop_update_owner.py",
    "scripts/desktop_release_download.py",
    "scripts/desktop_linux_update.py",
    "scripts/desktop_auto_update.py",
    "scripts/desktop_windows_updates.py",
    "scripts/desktop_update_authority.py",
    "scripts/desktop_update_recovery.py",
    "scripts/desktop_upgrade_image.py",
    "scripts/desktop_bridge.py",
    "scripts/mcp_artifact_download.py",
    "scripts/macos_transport_probe.py",
    "scripts/macos_desktop_docker.py",
    "scripts/macos_database_storage.py",
    "scripts/desktop_docker_access.py",
    "scripts/desktop_gpu.py",
    "scripts/linux_gpu_probe.py",
    "scripts/windows_gpu_bundle.py",
    "scripts/desktop_engine.py",
    "scripts/desktop_project.py",
    "scripts/desktop_search.py",
    "packaging/linux/docker_access.py",
    "packaging/linux/org.ai-station.docker-access.policy",
    "compose.yaml",
    "config/search/settings.yml",
    "LICENSE",
    "NOTICE",
    "COMMERCIAL.md",
)


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def copy_sources(destination):
    for name in SOURCE:
        source, target = ROOT / name, destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        else:
            shutil.copy2(source, target)


def python_archive(path):
    if not path.exists():
        with urllib.request.urlopen(PYTHON_URL, timeout=30) as source, path.open("xb") as output:
            total = 0
            while chunk := source.read(1024 * 1024):
                total += len(chunk)
                if total > 100 * 1024**2:
                    raise ValueError("The pinned Python distribution exceeded its expected bound")
                output.write(chunk)
    if digest(path) != PYTHON_SHA256:
        raise ValueError("The Python archive does not match its pinned publisher hash")


def file_manifest(root):
    result = {}
    for path in sorted(root.rglob("*")):
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError("The package contains a link outside its directory")
        if path.is_file():
            result[path.relative_to(root).as_posix()] = digest(path)
    return result


def release_number(value):
    if (
        not isinstance(value, str)
        or re.fullmatch(r"(?:0|[1-9][0-9]{0,4})(?:\.(?:0|[1-9][0-9]{0,4})){2}", value) is None
        or any(int(part) > 65535 for part in value.split("."))
    ):
        raise ValueError("Use a numeric major.minor.patch release version")
    return value


def release_source(version, head):
    """A private stable candidate must still describe the reviewed, clean source."""
    release_number(version)
    versions = [
        tomllib.loads((ROOT / part / "pyproject.toml").read_text())["project"]["version"]
        for part in ("backend", "host-runner")
    ]
    versions.append(json.loads((ROOT / "frontend/package.json").read_text())["version"])
    for name in ("backend/app/__init__.py", "host-runner/ai_station_runner/__init__.py"):
        # Inspect literals without importing application code or running setup.
        declarations = [
            node.value
            for node in ast.parse((ROOT / name).read_text()).body
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "__version__" for target in node.targets)
        ]
        if len(declarations) != 1 or not isinstance(declarations[0], ast.Constant):
            raise ValueError("Align literal runtime versions before stable packaging")
        versions.append(declarations[0].value)
    if versions != [version] * 5:
        raise ValueError("Align backend, Host Runner and frontend versions before stable packaging")
    observed = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=all"], cwd=ROOT, text=True
    ).strip()
    if observed != head or re.fullmatch(r"[a-f0-9]{40}", head) is None or dirty:
        raise ValueError("Stable packaging requires the same clean reviewed source throughout the build")


def bundle_identity(
    files, head, patch, *, windows_gpu=False, linux_gpu=False, release_version=None, preview_image_id=None
):
    fields = {"files": files, "head": head, "patch": hashlib.sha256(patch).hexdigest()}
    # Linux and Windows may carry identical offline files but grant different
    # installer actions. Freeze those choices too; keep legacy defaults intact.
    if windows_gpu or linux_gpu:
        fields["gpu_recipes"] = {
            "windows": WINDOWS_GPU_RECIPE if windows_gpu else None,
            "linux": WINDOWS_GPU_RECIPE if linux_gpu else None,
        }
    if release_version is not None:
        fields["release_version"] = release_version
    if preview_image_id is not None:
        fields["preview_image_id"] = preview_image_id
    return hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()


def build(
    output,
    *,
    allow_dirty=False,
    python_tar=None,
    windows_gpu=False,
    linux_gpu=False,
    gpu_cache=None,
    release_version=None,
):
    if release_version is not None and allow_dirty:
        raise ValueError("Stable packaging cannot use --allow-dirty")
    if gpu_cache is not None and not (windows_gpu or linux_gpu):
        raise ValueError("A Windows GPU cache requires the explicit Windows guest package option")
    if platform.system() != "Linux" or platform.machine().lower() not in {"x86_64", "amd64"}:
        raise RuntimeError("Build this package on Linux x86-64")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if release_version is not None:
        release_source(release_version, head)
    dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip()
    if dirty and not allow_dirty:
        raise RuntimeError(
            "Commit the reviewed source first; --allow-dirty is for private qualification only"
        )
    if output.exists() or output.is_symlink():
        raise ValueError("Choose a new package destination; existing output is never overwritten")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".desktop-build-", dir=output.parent) as temporary:
        stage = Path(temporary)
        bundle = stage / "bundle"
        bundle.mkdir()
        copy_sources(bundle)
        if windows_gpu or linux_gpu:
            shutil.copy2(ROOT / "scripts/windows_gpu_install.py", bundle / "scripts/windows_gpu_install.py")
            prepare_windows_gpu(bundle / "windows-gpu", cache=gpu_cache)
        if windows_gpu:
            bridge = bundle / "packaging/windows/guest_control.py"
            bridge.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / "packaging/windows/guest_control.py", bridge)
        if linux_gpu:
            shutil.copy2(ROOT / "scripts/linux_gpu_install.py", bundle / "scripts/linux_gpu_install.py")
            for name in ("gpu_access.py", "org.ai-station.gpu-access.policy"):
                target = bundle / "packaging/linux" / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / "packaging/linux" / name, target)
        shutil.copy2(ROOT / "packaging/linux/requirements.lock", bundle / "native-requirements.lock")
        files = file_manifest(bundle)
        patch = subprocess.check_output(["git", "diff", "HEAD"], cwd=ROOT)
        archive = python_tar or stage / "python.tar.gz"
        python_archive(archive)
        with tarfile.open(archive) as source:
            source.extractall(bundle, filter="data")
        python = bundle / "python/bin/python3"
        original_bin = {path.name for path in python.parent.iterdir()}
        run(
            "uv",
            "pip",
            "install",
            "--python",
            str(python),
            "--prefix",
            str(bundle / "python"),
            "--require-hashes",
            "--no-deps",
            "--no-installer-metadata",
            "-r",
            str(ROOT / "packaging/linux/requirements.lock"),
        )
        # Install a regular wheel, never an editable reference to the build tree.
        runner_source = stage / "runner-source"
        runner_source.mkdir()
        shutil.copy2(ROOT / "host-runner/pyproject.toml", runner_source / "pyproject.toml")
        shutil.copytree(bundle / "host-runner/ai_station_runner", runner_source / "ai_station_runner")
        run("uv", "build", "--wheel", "--out-dir", str(stage / "wheels"), str(runner_source))
        wheel = next((stage / "wheels").glob("*.whl"))
        run(
            "uv",
            "pip",
            "install",
            "--python",
            str(python),
            "--prefix",
            str(bundle / "python"),
            "--no-deps",
            "--no-installer-metadata",
            str(wheel),
        )
        for path in python.parent.iterdir():
            if path.name not in original_bin and path.is_file():
                path.unlink()  # Use python -m, never build-path console shebangs.
        env = {key: value for key, value in os.environ.items() if not key.startswith("PYTHON")}
        run(
            str(python),
            "-I",
            "-c",
            "import ssl,venv,av,numpy,httpx,dotenv; from ai_station_runner.app import app; assert app",
            env=env,
        )
        preview_image_id = None
        if dirty:
            # A private preview can ship untracked control-plane source that Git diff omits.
            iidfile = stage / "control-plane.iid"
            run("docker", "build", "--iidfile", str(iidfile), str(ROOT))
            preview_image_id = iidfile.read_text().strip()
            if not re.fullmatch(r"sha256:[a-f0-9]{64}", preview_image_id):
                raise ValueError("Docker returned an invalid preview image identity")
        identity = bundle_identity(
            files,
            head,
            patch,
            windows_gpu=windows_gpu,
            linux_gpu=linux_gpu,
            release_version=release_version,
            preview_image_id=preview_image_id,
        )
        image_tag = "ai-station:desktop-" + identity[:16]
        if preview_image_id is None:
            run("docker", "build", "-t", image_tag, str(ROOT))
        else:
            run("docker", "tag", preview_image_id, image_tag)
        image_id = subprocess.check_output(
            ["docker", "image", "inspect", image_tag, "--format", "{{.Id}}"], text=True
        ).strip()
        if preview_image_id is not None and image_id != preview_image_id:
            raise ValueError("The preview tag does not identify the built image")
        run("docker", "save", "--output", str(bundle / "control-plane.tar"), image_tag)
        (bundle / "station").write_text(
            '#!/bin/sh\nstation_root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)\n'
            'exec "$station_root/python/bin/python3" -I "$station_root/scripts/desktop.py" "$@"\n'
        )
        (bundle / "station").chmod(0o755)
        for cache in bundle.rglob("__pycache__"):
            if cache.is_dir() and not cache.is_symlink():
                shutil.rmtree(cache)
        metadata = {
            "schema": 1,
            "platform": "Linux",
            "architecture": "x86_64",
            "version": release_version or ("0.0.0+" + identity[:16]),
            "desktop_protocol": DESKTOP_PROTOCOL,
            "bundle_id": identity,
            "source_head": head,
            "source_epoch": int(
                subprocess.check_output(["git", "show", "-s", "--format=%ct", "HEAD"], cwd=ROOT, text=True)
            ),
            "source_dirty": bool(dirty),
            "image_tag": image_tag,
            "image_id": image_id,
            "python_source": {"url": PYTHON_URL, "sha256": PYTHON_SHA256},
            "files": file_manifest(bundle),
        }
        if windows_gpu:
            metadata["windows_gpu_recipe"] = WINDOWS_GPU_RECIPE
        if linux_gpu:
            metadata["linux_gpu_recipe"] = WINDOWS_GPU_RECIPE
        if release_version is not None:
            release_source(release_version, head)
            metadata["release_version"] = release_version
        (bundle / "desktop-manifest.json").write_text(json.dumps(metadata, indent=2) + "\n")
        os.rename(bundle, output)
    return metadata


def package_permissions(root):
    """OS-owned code must not inherit the builder's cooperative group-write umask."""
    root.chmod(0o755)
    for path in root.rglob("*"):
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            continue
        if stat.S_ISDIR(info.st_mode):
            path.chmod(0o755)
        elif stat.S_ISREG(info.st_mode):
            path.chmod(0o755 if info.st_mode & 0o111 else 0o644)
        else:
            raise ValueError("OS package inputs must be regular files, directories or inspected links")


def debian_version(metadata):
    if "release_version" in metadata:
        if (
            metadata.get("source_dirty") is not False
            or not isinstance(metadata.get("source_head"), str)
            or re.fullmatch(r"[a-f0-9]{40}", metadata["source_head"]) is None
        ):
            raise ValueError("A stable package requires an identified clean source")
        return release_number(metadata["release_version"])
    # Hashes identify bytes but cannot order updates. Preview also sorts after
    # the old experimental ~dev.<hash> scheme, without a forced downgrade.
    return f"0.1.0~preview.{metadata['source_epoch']}+{metadata['bundle_id'][:16]}"


def deb(bundle, metadata):
    result = bundle.with_suffix(".deb")
    if result.exists():
        raise ValueError("The Debian package already exists")
    gpu_field = ""
    if "windows_gpu_recipe" in metadata:
        if metadata["windows_gpu_recipe"] != WINDOWS_GPU_RECIPE:
            raise ValueError("Only the reviewed Windows GPU input recipe can be packaged")
        verify_windows_gpu(bundle / "windows-gpu")
        gpu_field = "X-AI-Station-WSL-GPU-Recipe: " + WINDOWS_GPU_RECIPE + "\n"
    if "linux_gpu_recipe" in metadata:
        if metadata["linux_gpu_recipe"] != WINDOWS_GPU_RECIPE:
            raise ValueError("Only the reviewed native Linux GPU input recipe can be packaged")
        verify_windows_gpu(bundle / "windows-gpu")
        gpu_field += "X-AI-Station-Linux-GPU-Recipe: " + WINDOWS_GPU_RECIPE + "\n"
    with tempfile.TemporaryDirectory(prefix=".desktop-deb-", dir=bundle.parent) as temporary:
        root = Path(temporary)
        shutil.copytree(bundle, root / "usr/lib/ai-station", symlinks=True)
        applications = root / "usr/share/applications"
        applications.mkdir(parents=True)
        (applications / "ai-station.desktop").write_text(
            "[Desktop Entry]\nType=Application\nName=AI Station\nComment=Your local AI workstation\n"
            "Exec=/usr/lib/ai-station/station\nIcon=ai-station\nTerminal=false\nCategories=Utility;Graphics;AudioVideo;\n"
        )
        icons = root / "usr/share/icons/hicolor/scalable/apps"
        icons.mkdir(parents=True)
        shutil.copy2(ROOT / "frontend/public/station.svg", icons / "ai-station.svg")
        control = root / "DEBIAN"
        control.mkdir()
        (control / "control").write_text(
            "Package: ai-station\nVersion: " + debian_version(metadata) + "\nArchitecture: amd64\n"
            "X-AI-Station-Desktop-Protocol: "
            + str(DESKTOP_PROTOCOL)
            + "\n"
            + gpu_field
            + "Maintainer: AI Station contributors\nSection: utils\nPriority: optional\n"
            "Depends: zenity, pkexec, passwd, login, libc6 (>= 2.35), docker.io | docker-ce-cli | docker-desktop, docker-compose-v2 | docker-compose-plugin | docker-desktop\n"
            "Description: Local AI workstation with a bundled native Python runner\n"
            " Development package. Docker must be available to the current user.\n"
        )
        helper = root / "usr/libexec/ai-station/docker-access"
        helper.parent.mkdir(parents=True)
        shutil.copy2(ROOT / "packaging/linux/docker_access.py", helper)
        helper.chmod(0o755)
        policy = root / "usr/share/polkit-1/actions"
        policy.mkdir(parents=True)
        shutil.copy2(
            ROOT / "packaging/linux/org.ai-station.docker-access.policy",
            policy / "org.ai-station.docker-access.policy",
        )
        if "linux_gpu_recipe" in metadata:
            gpu_helper = helper.with_name("gpu-access")
            shutil.copy2(bundle / "packaging/linux/gpu_access.py", gpu_helper)
            gpu_helper.chmod(0o755)
            shutil.copy2(
                bundle / "packaging/linux/org.ai-station.gpu-access.policy",
                policy / "org.ai-station.gpu-access.policy",
            )
        package_permissions(root)
        run("dpkg-deb", "--root-owner-group", "--build", str(root), str(result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--python-archive", type=Path, help="Reuse the same pinned, hash-verified archive")
    parser.add_argument("--allow-dirty", action="store_true")
    parser.add_argument(
        "--release-version", help="Build a clean stable-version candidate; does not tag or publish"
    )
    parser.add_argument("--deb", action="store_true")
    parser.add_argument(
        "--windows-gpu",
        action="store_true",
        help="Bundle offline toolkit inputs; never install them on the build host",
    )
    parser.add_argument("--gpu-cache", type=Path, help="Reuse a verified Windows GPU input bundle")
    parser.add_argument(
        "--linux-gpu",
        action="store_true",
        help="Bundle the reviewed native Linux graphics setup; never install it on the build host",
    )
    args = parser.parse_args()
    metadata = build(
        args.output.resolve(),
        allow_dirty=args.allow_dirty,
        python_tar=args.python_archive,
        windows_gpu=args.windows_gpu,
        linux_gpu=args.linux_gpu,
        gpu_cache=args.gpu_cache,
        release_version=args.release_version,
    )
    if args.deb:
        print(deb(args.output.resolve(), metadata))


if __name__ == "__main__":
    main()
