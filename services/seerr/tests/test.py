import json
import sys
from pathlib import Path
from uuid import uuid4

from service import client, run, write_json

url = "http://127.0.0.1:5055/api/v1"
api = client(url)
assert api.get("settings/public").json()["initialized"]
key = Path("/var/lib/apinix-seerr-setup/api-key")
api.headers["X-Api-Key"] = key.read_text().strip()
connection = Path("/run/connection")
connection.touch(mode=0o600)
connection.write_text(f"{uuid4()}\n")
settings = Path("/var/lib/seerr/settings.json")


def invocation() -> str:
    return run("systemctl", "show", "-p", "InvocationID", "--value", "seerr")


def apply() -> None:
    run("systemctl", "start", "apinix-seerr")


before = invocation()
preview = run("apinix-seerr-preview")
assert "network.trustProxy" in preview, preview
assert "radarr.movies" in preview, preview
assert before == invocation()
apply()
after = invocation()
assert before != after
saved = json.loads(settings.read_text())
radarr = saved["radarr"][0]
sonarr = saved["sonarr"][0]
assert radarr["activeProfileId"] == sonarr["activeProfileId"] == 42
assert sonarr["activeAnimeProfileId"] == 67
assert radarr["tags"] == sonarr["tags"] == [3]
assert sonarr["animeTags"] == [7]
assert "No changes" in run("apinix-seerr-preview")
apply()
assert after == invocation()


def check_priority(agent: str, expected: int, **options: int | None) -> None:
    path = f"settings/notifications/{agent}"
    received = Path("/run/media-endpoints/priority")
    received.unlink(missing_ok=True)
    data = api.get(path).json()
    data["types"] = 32
    for field, value in options.items():
        if value is None:
            del data["options"][field]
        else:
            data["options"][field] = value
    api.post(f"{path}/test", json=data)
    assert int(received.read_text()) == expected


# Send the saved priority, then exercise each sender's missing-field fallback.
check_priority("ntfy", 4)
check_priority("ntfy", 3, priority=None)
check_priority("gotify", 0)
check_priority("gotify", 7, priority=7)
check_priority("gotify", 1, priority=None)


def standalone(action: str) -> str:
    return run(
        "apinix",
        action,
        "seerr",
        "--url",
        url,
        "--api-key-file",
        str(key),
        "--strict",
        "--package-version",
        sys.argv[1],
        "--state-dir",
        "/run/standalone",
        "--config",
        "/run/standalone.json",
    )


def reconcile(declaration: dict, expected: str = "Updated") -> None:
    write_json("/run/standalone.json", declaration)
    assert expected in standalone("apply")
    assert "No changes" in standalone("apply")


# Numeric types must match the same built-in and custom sliders in order.
reconcile(
    {
        "resources": {
            "discoverSliders": [
                {"type": 4, "enabled": False},
                {"type": 17, "title": "Classics", "data": "classics", "enabled": True},
            ]
        }
    },
    "No changes",
)

users = api.get("user").json()["results"]
(alice,) = [user for user in users if user["email"] == "alice@example.org"]
preferences = f"user/{alice['id']}/settings"


def account(**fields: object) -> None:
    reconcile({"resources": {"users": {"alice@example.org": fields}}})


assert api.get("settings/main").json()["defaultPermissions"] == 32
assert api.get(f"{preferences}/permissions").json()["permissions"] == 1056
account(permissions=[])
account(general={"movieQuotaLimit": 3})
assert api.get(f"{preferences}/permissions").json()["permissions"] == 0

telegram = "settings/notifications/telegram"
notifications = f"{preferences}/notifications"
assert api.get(telegram).json()["types"] == 18
assert api.get(notifications).json()["notificationTypes"]["email"] == 12
account(notifications={"notificationTypes": {"email": []}})
types = api.get(notifications).json()["notificationTypes"]
assert types["email"] == 0
assert types["telegram"] == 2
assert api.get(telegram).json()["types"] == 18
reconcile({"settings": {"notificationsTelegram": {"types": []}}})
assert api.get(telegram).json()["types"] == 0
apply()
assert "No changes" in run("apinix-seerr-preview")

# Both servers have Movies. Selecting one must leave the other untouched.
plex = "settings/plex/library"
jellyfin = "settings/jellyfin/library"
api.post(f"{plex}/sync")
(movies,) = api.post(f"{jellyfin}/sync").json()
assert movies["name"] == "Movies"
selection = {"films": {"name": "Movies", "enabled": True}}
reconcile({"resources": {"plexLibraries": selection}})
libraries = api.get(plex).json()
assert {row["name"]: row["enabled"] for row in libraries} == {
    "Movies": True,
    "Series": False,
}
assert api.get(jellyfin).json() == [movies]
reconcile({"resources": {"jellyfinLibraries": selection}})
assert api.get(plex).json() == libraries
reconcile({"resources": {"jellyfinLibraries": {movies["id"]: {"enabled": False}}}})


# Change a managed action and an unmanaged one on the same rule.
(original,) = api.get("overrideRule").json()
(bob,) = [user for user in users if user["email"] == "bob@example.org"]
assert original["users"] == f"{alice['id']},{bob['id']}"


def override(**actions: object) -> None:
    entry = {
        "radarr": "movies",
        "genre": [35, 16],
        "userEmails": [bob["email"], alice["email"]],
        **actions,
    }
    reconcile({"resources": {"overrideRules": {"anime": entry}}})


def check_rule(profile: int, tags: str | None) -> dict:
    (rule,) = api.get("overrideRule").json()
    assert rule["id"] == original["id"]
    assert rule["users"] == original["users"]
    assert rule["genre"] == "16,35"
    assert rule["profileId"] == profile
    assert rule.get("tags") == tags
    assert rule["rootFolder"] == "/anime"
    return rule


override(profileName="Any", tags=["requested", 7])
check_rule(42, "3,7")
override(tags=[])
current = check_rule(42, None)
assert api.get("settings/radarr").json()[0]["tags"] == [3]
api.put(
    f"overrideRule/{current['id']}",
    json=current | {"rootFolder": "/changed", "tags": "7"},
)
sliders = api.get("settings/discover").json()
assert len(sliders) > 2
assert sliders[0]["type"] == 4
assert sliders[0]["enabled"] is False
assert sliders[1]["title"] == "Classics"
assert "overrideRules.anime" in run("apinix-seerr-preview")
apply()
check_rule(67, "7")
assert api.get("settings/radarr").json()[0]["activeProfileId"] == 42

# Rotate the secret, forcing replacement of existing connections by ID.
connection.write_text(f"{uuid4()}\n")
changes = run("apinix-seerr-preview")
assert "radarr.movies" in changes, changes
assert "sonarr.shows" in changes, changes
apply()
assert "No changes" in run("apinix-seerr-preview")
assert after == invocation()
saved = json.loads(settings.read_text())
assert len(saved["radarr"]) == len(saved["sonarr"]) == 1
assert saved["radarr"][0]["apiKey"] == connection.read_text().strip()
