import argparse
import os
import sys
from pathlib import Path
from time import monotonic, sleep

import httpx

from apinix.client import connect, retry_read
from apinix.provision import (
    administrator_password,
    begin_setup,
    save_key,
    temporary_server,
)
from apinix.records import indexed

from .auth import CLIENT, authorization


def setup(client: httpx.Client, administrator: str, password: str, state: Path) -> None:
    info = retry_read(
        lambda: client.get("/System/Info/Public").raise_for_status()
    ).json()
    begin_setup(state, info["Id"], initialized=info["StartupWizardCompleted"])

    if not info["StartupWizardCompleted"]:
        print("Initializing administrator", flush=True)
        retry_read(lambda: client.get("/Startup/FirstUser").raise_for_status())
        response = client.post(
            "/Startup/User", json={"Name": administrator, "Password": password}
        )
        # A restart after setting the password returns 403. Verify ownership
        # by authenticating before completing an interrupted wizard.
        if response.status_code != httpx.codes.FORBIDDEN:
            response.raise_for_status()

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
    if not info["StartupWizardCompleted"]:
        client.post("/Startup/Complete").raise_for_status()

    def keys() -> dict[str, dict[str, object]]:
        response = client.get("/Auth/Keys").raise_for_status()
        return indexed(response.json()["Items"], "AppName")

    existing = keys()
    if "Apinix" not in existing:
        client.post("/Auth/Keys", params={"app": "Apinix"}).raise_for_status()
        existing = keys()
    save_key(state, existing["Apinix"].get("AccessToken"))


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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("administrator")
    parser.add_argument("server", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    state = Path(os.environ["STATE_DIRECTORY"])
    try:
        password = administrator_password()
        with (
            temporary_server(args.server),
            connect("http://127.0.0.1:8096", {"Authorization": CLIENT}) as client,
        ):
            wait_ready(client)
            setup(client, args.administrator, password, state)
    except (OSError, RuntimeError, ValueError, httpx.HTTPError) as error:
        print(f"Jellyfin setup failed: {error}", file=sys.stderr)
        return 1
    return 0
