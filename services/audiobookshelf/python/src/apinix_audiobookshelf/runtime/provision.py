"""Initialize a private Audiobookshelf instance and save its one-time API key."""

import argparse
from pathlib import Path

import httpx

from apinix.client import connect, retry_read
from apinix.provision import (
    local_parser,
    provision_local,
    require_fresh,
    save_key,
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


def setup(client: httpx.Client, state: Path, name: str, password: str) -> None:
    status = retry_read(lambda: client.get("/status").raise_for_status()).json()
    require_fresh(state, initialized=status["isInit"])

    root = {"username": name, "password": password}
    client.post("/init", json={"newRoot": root}).raise_for_status()
    user = client.post("/login", json=root).raise_for_status().json()["user"]
    if user["username"] != name:
        raise ValueError("Unexpected Audiobookshelf administrator")
    save_key(state, create_key(client, user))


def provision(args: argparse.Namespace, password: str) -> None:
    with connect(args.url, {}) as client:
        setup(client, args.state_dir, args.administrator, password)


def local_server(args: argparse.Namespace) -> tuple[list[str], str]:
    command = [args.server, "--host", "127.0.0.1", "--port", args.port]
    return command, f"http://127.0.0.1:{args.port}"


def main() -> int:
    parser = local_parser(__doc__)
    parser.add_argument("server")
    parser.add_argument("port")
    return provision_local("Audiobookshelf", parser, local_server, provision)
