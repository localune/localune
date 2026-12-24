"""Internal Linux connection service for the private native Mac Runner."""

import argparse
import http.client
import json
import os
import socket
import sys
from pathlib import Path

SOCKET = Path("/runner/runner.sock")
CREDENTIALS = Path("/connection")


def port():
    value = os.environ.get("AI_STATION_NATIVE_CONNECTION_PORT", "")
    if not value.isascii() or not value.isdecimal() or not 1024 <= int(value) <= 65535:
        raise ValueError("The native connection requires its supervisor-selected port")
    return int(value)


def health():
    """A fixed HTTP health request traverses both sockets and authenticated TLS."""
    connection = http.client.HTTPConnection("runner", timeout=6)
    channel = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        channel.settimeout(6)
        channel.connect(str(SOCKET))
        connection.sock = channel
        connection.request("GET", "/health", headers={"Connection": "close"})
        response = connection.getresponse()
        raw = response.read(65537)
        if response.status != 200 or len(raw) > 65536:
            return False
        value = json.loads(raw)
        return isinstance(value, dict) and value.get("status") == "ok"
    except (OSError, ValueError, http.client.HTTPException):
        return False
    finally:
        connection.close()
        channel.close()


async def serve():
    import asyncio
    import signal
    from concurrent.futures import ThreadPoolExecutor

    if sys.platform != "linux" or os.geteuid() == 0:
        raise ValueError("The connection service requires an ordinary Linux container user")
    # Health probes use only the HTTP client. Avoid initializing the
    # asynchronous server and bridge on every Docker health check.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import desktop_link

    selected = port()
    done = asyncio.Event()
    loop = asyncio.get_running_loop()
    # DNS uses the event loop's thread pool. Keep it below this service's
    # 16-process/thread limit even on hosts with many CPUs and concurrent calls.
    loop.set_default_executor(ThreadPoolExecutor(max_workers=4, thread_name_prefix="station-dns"))
    for signum in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(signum, done.set)
    try:
        async with desktop_link.proxy(CREDENTIALS, SOCKET, selected):
            await done.wait()
    finally:
        for signum in (signal.SIGINT, signal.SIGTERM):
            loop.remove_signal_handler(signum)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--health", action="store_true")
    args = parser.parse_args()
    try:
        if args.health:
            raise SystemExit(0 if health() else 1)
        import asyncio

        asyncio.run(serve())
    except (OSError, ValueError, RuntimeError):
        # No request, certificate data, native paths or tracebacks in app logs.
        raise SystemExit("The private native Runner connection is unavailable") from None
