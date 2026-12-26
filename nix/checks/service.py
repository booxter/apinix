"""Helpers for integration tests running inside a NixOS container."""
# ruff: noqa: INP001

import json
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

import httpx


def client(url: str) -> httpx.Client:
    return httpx.Client(
        base_url=url,
        timeout=30,
        event_hooks={"response": [httpx.Response.raise_for_status]},
    )


def run(command: str, *args: str) -> str:
    return subprocess.check_output(  # noqa: S603 - commands from the test script
        [f"/run/current-system/sw/bin/{command}", *args], text=True
    ).strip()


def wait_until(ready: Callable[[], bool], timeout: int = 30) -> None:
    deadline = time.monotonic() + timeout
    while not ready():
        if time.monotonic() >= deadline:
            raise TimeoutError(ready.__name__)
        time.sleep(1)


def write_json(path: str, data: object) -> None:
    target = Path(path)
    target.touch(mode=0o600)
    target.write_text(json.dumps(data))
