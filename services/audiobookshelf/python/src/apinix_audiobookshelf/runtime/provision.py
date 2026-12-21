"""Initialize a private Audiobookshelf instance and save its one-time API key."""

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

KEY_NAME = "Apinix"


def create_key(client: httpx.Client, user: dict[str, object]) -> str:
    token = user["accessToken"]
    if user["type"] != "root" or not isinstance(token, str) or not token:
        raise ValueError("Expected a root session")
    client.headers["Authorization"] = f"Bearer {token}"
    keys = client.get("/api/api-keys").raise_for_status().json()["apiKeys"]
    if any(key["name"] == KEY_NAME for key in keys):
        raise ValueError("Restore the missing Apinix key or supply apiKeyFile")
    payload = {"name": KEY_NAME, "userId": user["id"], "isActive": True}
    result = client.post("/api/api-keys", json=payload).raise_for_status()
    return result.json()["apiKey"]["apiKey"]


def setup(
    client: httpx.Client, state: Path, database: Path, name: str, password: str
) -> None:
    status = retry_read(lambda: client.get("/status").raise_for_status()).json()
    initialized = status["isInit"]
    if not isinstance(initialized, bool):
        raise TypeError("Invalid initialization state")
    # Audiobookshelf exposes no server ID. Resume only on the same SQLite file.
    identity = database.stat()
    begin_setup(state, f"{identity.st_dev}:{identity.st_ino}", initialized=initialized)
    root = {"username": name, "password": password}
    if not initialized:
        client.post("/init", json={"newRoot": root}).raise_for_status()
    user = client.post("/login", json=root).raise_for_status().json()["user"]
    save_key(state, create_key(client, user))


def arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--database", type=Path, required=True)


def provision(args: argparse.Namespace, password: str) -> None:
    with connect(args.url, {}) as client:
        setup(client, args.state_dir, args.database, args.administrator, password)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("administrator")
    parser.add_argument("server")
    parser.add_argument("port")
    args = parser.parse_args()
    state = Path(os.environ["STATE_DIRECTORY"].split(":")[0])
    database = Path("config/absdatabase.sqlite")
    command = [args.server, "--host", "127.0.0.1", "--port", args.port]
    try:
        with (
            temporary_server(command),
            connect(f"http://127.0.0.1:{args.port}", {}) as client,
        ):
            setup(client, state, database, args.administrator, administrator_password())
    except (OSError, KeyError, TypeError, ValueError, httpx.HTTPError) as error:
        parser.exit(1, f"Audiobookshelf setup failed: {error}\n")
    return 0
