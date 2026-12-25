"""Initialize a local Jellyfin server and issue an API key."""

import argparse
from pathlib import Path
from time import monotonic, sleep

import httpx

from apinix.client import connect, retry_read
from apinix.provision import (
    local_parser,
    provision_local,
    require_fresh,
    save_key,
)
from apinix.records import indexed

from .auth import CLIENT, authorization


def setup(client: httpx.Client, administrator: str, password: str, state: Path) -> None:
    info = retry_read(
        lambda: client.get("/System/Info/Public").raise_for_status()
    ).json()
    require_fresh(state, initialized=info["StartupWizardCompleted"])

    print("Initializing administrator", flush=True)
    retry_read(lambda: client.get("/Startup/FirstUser").raise_for_status())
    client.post(
        "/Startup/User", json={"Name": administrator, "Password": password}
    ).raise_for_status()

    print("Authenticating administrator", flush=True)
    session = (
        client.post(
            "/Users/AuthenticateByName",
            json={"Username": administrator, "Pw": password},
        )
        .raise_for_status()
        .json()
    )
    client.headers["Authorization"] = authorization(session["AccessToken"])
    client.post("/Startup/Complete").raise_for_status()

    client.post("/Auth/Keys", params={"app": "Apinix"}).raise_for_status()
    response = client.get("/Auth/Keys").raise_for_status()
    keys = indexed(response.json()["Items"], "AppName")
    save_key(state, keys["Apinix"].get("AccessToken"))


def wait_ready(client: httpx.Client) -> None:
    # The temporary startup UI also answers /System/Info/Public, always
    # reporting an unfinished wizard. Only trust the main API.
    deadline = monotonic() + 75
    while monotonic() < deadline:
        try:
            response = client.get("/health")
            if response.text.strip() == "Healthy":
                return
        except httpx.TransportError:
            pass
        sleep(0.5)
    raise TimeoutError("Jellyfin did not become healthy")


def provision(args: argparse.Namespace, password: str) -> None:
    with connect(args.url, {"Authorization": CLIENT}) as client:
        wait_ready(client)
        setup(client, args.administrator, password, args.state_dir)


def local_server(args: argparse.Namespace) -> tuple[list[str], str]:
    return args.server, "http://127.0.0.1:8096"


def main() -> int:
    parser = local_parser(__doc__)
    parser.add_argument("server", nargs=argparse.REMAINDER)
    return provision_local("Jellyfin", parser, local_server, provision)
