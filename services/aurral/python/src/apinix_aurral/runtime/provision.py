"""Create the first local administrator in a private network namespace."""

import argparse
import os
from pathlib import Path

import httpx

from apinix.client import connect, retry_read
from apinix.provision import (
    administrator_password,
    begin_setup,
    save_key,
    temporary_server,
)


def setup(
    client: httpx.Client, state: Path, name: str, database: Path, password: str
) -> None:
    def onboarding() -> bool:
        response = client.get("/health/bootstrap").raise_for_status()
        required = response.json()["onboardingRequired"]
        if not isinstance(required, bool):
            raise TypeError("Invalid onboarding state")
        return required

    fresh = retry_read(onboarding)
    # Aurral has no public server ID. Bind retries to the SQLite file
    # opened by this private instance, then authenticate before saving a key.
    identity = database.stat()
    begin_setup(state, f"{identity.st_dev}:{identity.st_ino}", initialized=not fresh)
    if fresh:
        response = client.post(
            "/onboarding/complete", json={"authUser": name, "authPassword": password}
        )
    else:
        response = client.post(
            "/auth/login", json={"username": name, "password": password}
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


def arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--database", type=Path, required=True)


def provision(args: argparse.Namespace, password: str) -> None:
    with connect(args.url, {}) as client:
        setup(client, args.state_dir, args.administrator, args.database, password)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("administrator")
    parser.add_argument("server")
    args = parser.parse_args()
    state = Path(os.environ["STATE_DIRECTORY"].split(":")[0])
    data = Path(os.environ["AURRAL_DATA_DIR"])
    database = Path(os.environ.get("AURRAL_DB_PATH", data / "aurral.db"))
    url = f"http://127.0.0.1:{os.environ['PORT']}/api"
    try:
        with temporary_server([args.server]), connect(url, {}) as client:
            setup(client, state, args.administrator, database, administrator_password())
    except (OSError, KeyError, TypeError, ValueError, httpx.HTTPError) as error:
        parser.exit(1, f"Aurral setup failed: {error}\n")
    return 0
