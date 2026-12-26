import subprocess
import sys
from pathlib import Path
from stat import S_IMODE

from service import client, run, wait_until, write_json

url = "http://127.0.0.1:8000"
server = client(url)
key = Path("/run/key")


def declare_reader(password: str) -> None:
    reader = {
        "password": password,
        "managePassword": True,
        "isActive": True,
        "permissions": {"accessAllLibraries": False},
        "libraryNames": ["Books"],
    }
    write_json("/run/readers", {"private-reader": reader})


def login(credentials: dict[str, str]) -> str:
    token = server.post("login", json=credentials).json()["user"]["accessToken"]
    assert token
    return token


def pid() -> str:
    return run("systemctl", "show", "-p", "MainPID", "--value", "audiobookshelf")


def apply() -> None:
    run("systemctl", "start", "apinix-audiobookshelf")


def preview() -> str:
    return run("apinix-audiobookshelf-preview")


declare_reader("initial-password")
devices = [
    {
        "name": "Reader",
        "email": "reader@example.org",
        "availabilityOption": "adminOrUp",
        "users": [],
    }
]
write_json("/run/devices", devices)
smtp = Path("/run/smtp-user")
smtp.touch(mode=0o600)
smtp.write_text("books@example.org\n")
owner = {"username": "owner", "password": "example"}
server.post("init", json={"newRoot": owner})
token = login(owner)
key.touch(mode=0o600)
key.write_text(token + "\n")
api = client(f"{url}/api")
api.headers["Authorization"] = f"Bearer {token}"

before = pid()
apply()
after = pid()
assert before != after
assert preview() == "No changes"
email = api.get("emails/settings").json()["settings"]
assert email["user"] == "books@example.org"
assert email["ereaderDevices"][0]["email"] == "reader@example.org"

write_json("/run/readers", {"pending-reader": {"providedByOpenID": True}})
write_json(
    "/run/devices",
    [
        {
            "name": "Reader",
            "email": "reader@example.org",
            "availabilityOption": "specificUsers",
            "userNames": ["pending-reader"],
        }
    ],
)
apply()
report = preview()
assert "waiting for OpenID login" in report
assert "pending-reader" not in report
assert (
    api.get("emails/settings").json()["settings"]["ereaderDevices"]
    == email["ereaderDevices"]
)
write_json("/run/devices", devices)

declare_reader("rotated-password")
assert preview() == "Would update users (private: 1)"
apply()
assert preview() == "No changes"
login({"username": "private-reader", "password": "rotated-password"})


def books() -> dict:
    libraries = api.get("libraries").json()["libraries"]
    (library,) = [entry for entry in libraries if entry["name"] == "Books"]
    return library


def folder_id() -> str:
    (folder,) = [
        item for item in books()["folders"] if item["fullPath"] == "/srv/books"
    ]
    return folder["id"]


original = folder_id()
rule = api.get("notifications").json()["settings"]["notifications"][0]["id"]
api.patch("emails/settings", json={"host": "changed", "port": 2525})
assert api.get("emails/settings").json()["settings"]["pass"] is not None
assert api.get("notifications").json()["settings"]["maxNotificationQueue"] == 25
api.patch(f"notifications/{rule}", json={"id": rule, "titleTemplate": "changed"})
drift = preview()
assert "email.host" in drift
assert "notifications.backup" in drift
apply()
assert api.get("emails/settings").json()["settings"]["port"] == 2525
assert original == folder_id()
assert after == pid()
assert preview() == "No changes"

# Media IDs come from the server after scanning the two local tracks.
options = [
    "audiobookshelf",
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
    "/run/media.json",
]


def reconcile(resources: dict) -> None:
    write_json("/run/media.json", {"resources": resources})
    expected = run("apinix", "preview", *options)
    assert "Would" in expected, expected
    assert expected == run("apinix", "preview", *options)
    run("apinix", "apply", *options)
    assert "No changes" in run("apinix", "preview", *options)


conflict = {
    "resourceFiles": {"users": "/run/readers"},
    "resources": {"libraries": {"Books": {"absent": True}}},
}
write_json("/run/media.json", conflict)
result = subprocess.run(  # noqa: S603 - fixed test command
    ["/run/current-system/sw/bin/apinix", "apply", *options],
    text=True,
    capture_output=True,
    check=False,
)
assert result.returncode != 0
error = result.stdout + result.stderr
assert "reference to removed" in error
assert "private-reader" not in error

library = books()["id"]
api.post(f"libraries/{library}/scan")
items = f"libraries/{library}/items"


def scanned() -> bool:
    return api.get(items).json()["total"] == 2


wait_until(scanned)
first, second = [item["id"] for item in api.get(items).json()["results"]]
reconcile(
    {
        "libraries": {"Books": {"folders": [{"fullPath": "/srv/extra"}]}},
        "collections": {"Stories": {"libraryName": "Books", "books": [first]}},
        "playlists": {
            "Drive": {"libraryName": "Books", "items": [{"libraryItemId": first}]}
        },
        "feeds": {
            "local": {
                "entityType": "libraryItem",
                "entityId": first,
                "serverAddress": url,
            }
        },
        "shares": {
            first: {
                "slugFile": "/run/password",
                "expiresAt": 0,
                "isDownloadable": False,
            }
        },
    }
)
assert original == folder_id()
reconcile(
    {
        "libraries": {"Books": {"removeFolders": ["/srv/extra"]}},
        "collections": {"Stories": {"books": [second, first]}},
        "playlists": {"Drive": {"items": [{"libraryItemId": second}]}},
        "shares": {first: {"isDownloadable": True, "replace": True}},
    }
)
reconcile(
    {
        "collections": {"Stories": {"absent": True}},
        "playlists": {"Drive": {"absent": True}},
        "feeds": {"local": {"absent": True}},
        "shares": {first: {"absent": True}},
    }
)
assert scanned()

issue = {"userName": "owner", "issue": True, "isActive": True}
reconcile({"apiKeys": {"first": issue}})
reconcile({"apiKeys": {"first": {"absent": True}, "second": issue}})
assert S_IMODE(Path("/run/standalone/keys/second").stat().st_mode) == 0o600
assert [entry["name"] for entry in api.get("api-keys").json()["apiKeys"]] == ["second"]
reconcile(
    {
        "metadataProviders": {
            "Local": {
                "url": "http://127.0.0.1:9100",
                "mediaType": "book",
                "replace": True,
            }
        }
    }
)
reconcile(
    {
        "metadataProviders": {"Local": {"absent": True}},
        "apiKeys": {"second": {"absent": True}},
        "podcasts": {"/srv/podcasts/Local": {"absent": True}},
    }
)
