"""Initialize a local Seerr instance with a Jellyfin administrator."""

import argparse
import os
import socket
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from apinix.client import connect, retry_read
from apinix.provision import (
    administrator_password,
    require_fresh,
    save_key,
    temporary_server,
)
from apinix.records import mapping

from . import configure_csrf

# MediaServerType in server/constants/server.ts.
JELLYFIN = 2
NOT_CONFIGURED = 4


def connection(address: str) -> dict[str, object]:
    url = httpx.URL(address)
    if (
        not url.host
        or url.userinfo
        or url.query
        or url.fragment
        or not (
            url.scheme == "https"
            or (url.scheme == "http" and url.host in {"localhost", "127.0.0.1", "::1"})
        )
    ):
        raise ValueError("Use HTTPS or a loopback URL for Jellyfin")
    return {
        "hostname": url.host,
        "port": url.port or (443 if url.scheme == "https" else 80),
        "useSsl": url.scheme == "https",
        "urlBase": url.path.rstrip("/"),
    }


@dataclass(frozen=True)
class JellyfinAccount:
    name: str
    address: str
    password: str = field(repr=False)


def setup(client: httpx.Client, state: Path, account: JellyfinAccount) -> None:
    configure_csrf(client)
    public = retry_read(
        lambda: client.get("/settings/public").raise_for_status()
    ).json()
    require_fresh(state, initialized=public["initialized"])
    if public["mediaServerType"] != NOT_CONFIGURED:
        raise ValueError("Seerr already has a media server. Finish setup manually.")

    body = connection(account.address)
    body.update(username=account.name, password=account.password, serverType=JELLYFIN)
    user = client.post("/auth/jellyfin", json=body).raise_for_status().json()
    if user["id"] != 1:
        raise ValueError("Expected the Seerr owner")
    settings = client.get("/settings/main").raise_for_status().json()
    key = mapping(settings, "main").get("apiKey")
    if not isinstance(key, str) or not key:
        raise ValueError("Missing Seerr API key")
    # Prove the key works on its own before completing the wizard.
    client.cookies.clear()
    client.headers["X-Api-Key"] = key
    owner = client.get("/auth/me").raise_for_status().json()
    if owner["id"] != 1 or owner.get("jellyfinUsername") != account.name:
        raise ValueError("Unexpected Seerr owner")
    client.post("/settings/initialize").raise_for_status()
    result = client.get("/settings/public").raise_for_status().json()
    if result["initialized"] is not True:
        raise ValueError("Seerr setup did not complete")
    save_key(state, key)


def arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--jellyfin-url", required=True)


def provision(args: argparse.Namespace, password: str) -> None:
    with connect(args.url, {}) as client:
        setup(
            client,
            args.state_dir,
            JellyfinAccount(args.administrator, args.jellyfin_url, password),
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("administrator")
    parser.add_argument("jellyfin")
    parser.add_argument("version", type=int)
    parser.add_argument("server")
    args = parser.parse_args()
    state = Path(os.environ["STATE_DIRECTORY"].split(":")[0])
    try:
        # Keep the setup wizard off the public service port.
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            host, port = listener.getsockname()
        os.environ.update(HOST=host, PORT=str(port))
        url = f"http://{host}:{port}/api/v{args.version}"
        with temporary_server([args.server]), connect(url, {}) as client:
            setup(
                client,
                state,
                JellyfinAccount(
                    args.administrator, args.jellyfin, administrator_password()
                ),
            )
    except (OSError, KeyError, TypeError, ValueError, httpx.HTTPError) as error:
        parser.exit(1, f"Seerr setup failed: {error}\n")
    return 0
