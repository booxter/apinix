from pathlib import Path
from uuid import uuid4

from service import client, run

api = client("http://127.0.0.1:3001/api")
api.headers["X-Api-Key"] = Path("/run/key").read_text().strip()


def apply() -> None:
    run("systemctl", "start", "apinix-aurral")
    assert "No changes" in run("apinix-aurral-preview")


owner = {"authUser": "owner", "authPassword": "test-password"}
api.post("onboarding/complete", json=owner)
api.post(
    "settings",
    json={
        "inbox": {"shows": False},
        "integrations": {"prowlarr": {"indexers": {"2": {"priority": 31}}}},
    },
)
assert "server." in run("apinix-aurral-preview")
apply()

api.post("settings", json={"dateTimeFormat": "browser"})
connection = str(uuid4())
Path("/run/connection").write_text(connection + "\n")
preview = run("apinix-aurral-preview")
assert "server.dateTimeFormat" in preview
assert "server.integrations" in preview
apply()

settings = api.get("settings").json()
assert settings["inbox"]["shows"] is False
assert settings["inbox"]["news"] is False
integrations = settings["integrations"]
assert integrations["prowlarr"]["indexers"]["2"]["priority"] == 31
assert integrations["slskd"]["apiKey"] == connection
