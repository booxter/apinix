import argparse
import os
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic, sleep

import httpx

from ..client import connect, retry_read
from ..records import indexed

CLIENT = 'MediaBrowser Client="Apinix", Device="NixOS", DeviceId="apinix", Version="1"'


def setup(client: httpx.Client, administrator: str, password: str, state: Path) -> None:
    info = retry_read(
        lambda: client.get("/System/Info/Public").raise_for_status()
    ).json()
    pending = state / "pending"
    if pending.exists():
        if pending.read_text() != info["Id"]:
            raise ValueError("Jellyfin server changed during setup")
    elif info["StartupWizardCompleted"]:
        raise ValueError("Jellyfin is already initialized. Supply apiKeyFile.")
    else:
        pending.write_text(info["Id"])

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
    client.headers["Authorization"] = f'{CLIENT}, Token="{session["AccessToken"]}"'
    if not info["StartupWizardCompleted"]:
        client.post("/Startup/Complete").raise_for_status()

    def keys() -> dict[str, dict[str, object]]:
        response = client.get("/Auth/Keys").raise_for_status()
        return indexed(response.json()["Items"], "AppName")

    existing = keys()
    if "Apinix" not in existing:
        client.post("/Auth/Keys", params={"app": "Apinix"}).raise_for_status()
        existing = keys()
    key = existing["Apinix"].get("AccessToken")
    if not isinstance(key, str) or not key:
        raise ValueError("Missing Jellyfin API key")
    with NamedTemporaryFile(mode="w", dir=state, delete=False) as output:
        output.write(key)
    Path(output.name).replace(state / "api-key")
    pending.unlink()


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


def administrator_password() -> str:
    source = Path(os.environ["CREDENTIALS_DIRECTORY"]) / "password"
    password = source.read_text().rstrip("\r\n")
    if not password.strip():
        raise ValueError("Empty administrator password")
    return password


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("administrator")
    parser.add_argument("server", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    state = Path(os.environ["STATE_DIRECTORY"])
    try:
        password = administrator_password()
        # The NixOS unit supplies the Jellyfin command as an argument vector.
        with subprocess.Popen(  # noqa: S603
            args.server, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT
        ) as server:
            try:
                with connect(
                    "http://127.0.0.1:8096", {"Authorization": CLIENT}
                ) as client:
                    wait_ready(client)
                    setup(client, args.administrator, password, state)
            finally:
                server.terminate()
                try:
                    server.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    server.kill()
                    print("Timed out stopping temporary Jellyfin", file=sys.stderr)
    except (OSError, RuntimeError, ValueError, httpx.HTTPError) as error:
        print(f"Jellyfin setup failed: {error}", file=sys.stderr)
        return 1
    return 0
