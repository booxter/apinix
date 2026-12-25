"""Create the first local administrator in a private network namespace."""

import argparse
import os
from pathlib import Path

import httpx

from apinix.client import connect, retry_read
from apinix.provision import (
    local_parser,
    provision_local,
    require_fresh,
    save_key,
)


def setup(client: httpx.Client, state: Path, name: str, password: str) -> None:
    def onboarding() -> bool:
        response = client.get("/health/bootstrap").raise_for_status()
        required = response.json()["onboardingRequired"]
        if not isinstance(required, bool):
            raise TypeError("Invalid onboarding state")
        return required

    require_fresh(state, initialized=not retry_read(onboarding))

    response = client.post(
        "/onboarding/complete", json={"authUser": name, "authPassword": password}
    )
    token = response.raise_for_status().json()["token"]
    if not isinstance(token, str) or not token:
        raise ValueError("Missing administrator session")
    client.headers["Authorization"] = f"Bearer {token}"
    try:
        user = client.get("/auth/me").raise_for_status().json()["user"]
        if user["username"] != name or user["role"] != "admin" or onboarding():
            raise ValueError("Unexpected Aurral administrator or incomplete setup")
        key = client.get("/auth/api-key").raise_for_status().json()["apiKey"]
    finally:
        client.post("/auth/logout").raise_for_status()
    save_key(state, key)


def provision(args: argparse.Namespace, password: str) -> None:
    with connect(args.url, {}) as client:
        setup(client, args.state_dir, args.administrator, password)


def local_server(args: argparse.Namespace) -> tuple[list[str], str]:
    return [args.server], f"http://127.0.0.1:{os.environ['PORT']}/api"


def main() -> int:
    parser = local_parser(__doc__)
    parser.add_argument("server")
    return provision_local("Aurral", parser, local_server, provision)
