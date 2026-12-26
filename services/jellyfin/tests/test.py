import json
import secrets
import subprocess
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

Row = dict[str, Any]

sections = json.loads(Path("/etc/sections.json").read_text())
token = ""


def api(path: str, data: Row | list[Row] | None = None) -> Row | list[Row] | None:
    headers = {
        "Content-Type": "application/json",
        "Authorization": (
            'MediaBrowser Client="Test", Device="NixOS", DeviceId="test", '
            f'Version="1", Token="{token}"'
        ),
    }
    body = json.dumps(data).encode() if data is not None else None
    request = Request("http://127.0.0.1:8096" + path, body, headers)
    # The scheme and loopback host are fixed by the test above.
    with urlopen(request, timeout=30) as response:  # noqa: S310
        return json.loads(response.read() or "null")


def jellyfin_invocation() -> str:
    return subprocess.check_output(
        [
            "/run/current-system/sw/bin/systemctl",
            "show",
            "-P",
            "InvocationID",
            "jellyfin",
        ],
        text=True,
    ).strip()


def preview() -> str:
    return subprocess.check_output(
        ["/run/current-system/sw/bin/apinix-jellyfin-preview"], text=True
    ).strip()


def apply() -> None:
    subprocess.run(
        ["/run/current-system/sw/bin/systemctl", "start", "apinix-jellyfin"], check=True
    )
    assert preview() == "No changes"


owner = api("/Startup/FirstUser")
api("/Startup/Complete", {})
token = api("/Users/AuthenticateByName", {"Username": owner["Name"]})["AccessToken"]
api("/Auth/Keys?app=Test", {})
token = next(
    key["AccessToken"] for key in api("/Auth/Keys")["Items"] if key["AppName"] == "Test"
)
key_file = Path("/run/jellyfin-key")
key_file.touch(mode=0o600)
key_file.write_text(token)
api("/Repositories", [{"Name": "Local", "Url": "http://127.0.0.1:9001/manifest.json"}])

for name, section in sections.items():
    current = api(section["path"])
    if name == "system":
        current["TrickplayOptions"].update(ProcessThreads=2, TileWidth=8)
    api(section["writePath"], current | section["drift"])

plugin = "/Plugins/a629c0dafac54c7e931a7174223f14c8/Configuration"
replace_album = not api(plugin)["ReplaceAlbumName"]
Path("/run/audiodb.json").write_text(json.dumps({"ReplaceAlbumName": replace_album}))
guide = secrets.token_hex()
provider_file = Path("/run/guide-secret")
provider_file.touch(mode=0o600)
provider_file.write_text(guide)
certificate = secrets.token_hex()
secret = Path("/run/certificate-secret")
secret.touch(mode=0o600)
secret.write_text(certificate)
password = secrets.token_hex()
password_file = Path("/run/alice")
password_file.touch(mode=0o600)
password_file.write_text(password)
before = jellyfin_invocation()
report = preview()
language_tags = "e6ee25c2d12c4382a48c66ee9c1c33cb"
scan = "LanguageTagsSetsRefreshLibraryTask"
assert f"plugins.{language_tags}" in report
assert f"scheduledTasks.{scan} (pending restart)" in report
assert not any(item["Id"] == language_tags for item in api("/Plugins"))
assert not any(task["Key"] == scan for task in api("/ScheduledTasks"))
assert "users.alice" in report
assert password not in report
assert not any(user["Name"] == "alice" for user in api("/Users"))
assert "scheduledTasks.DeleteCacheFiles" in report
assert "apiKeys.Example" in report
assert guide not in report
assert certificate not in report
assert "libraries.Movies" in report
assert not api("/Library/VirtualFolders")
for name, section in sections.items():
    assert name + "." in report, report
    assert section["drift"].items() <= api(section["path"]).items(), name

apply()
restarted = jellyfin_invocation()
assert restarted != before
installed = next(item for item in api("/Plugins") if item["Id"] == language_tags)
assert installed["Status"] == "Active"
scheduled = next(task for task in api("/ScheduledTasks") if task["Key"] == scan)
assert scheduled["Triggers"] == [
    {"Type": "DailyTrigger", "TimeOfDayTicks": 108000000000}
]
for name, section in sections.items():
    assert section["managed"].items() <= api(section["path"]).items(), name
(provider,) = api("/System/Configuration/livetv")["ListingProviders"]
assert provider["Password"] == guide
assert provider["ChannelMappings"] == [{"Name": "tuner", "Value": "provider"}]
assert api("/System/Configuration/network")["CertificatePassword"] == certificate
options = api("/System/Configuration")["TrickplayOptions"]
assert options["ProcessThreads"] == 4
assert options["TileWidth"] == 8
apply()
assert jellyfin_invocation() == restarted


def movies() -> Row:
    (folder,) = api("/Library/VirtualFolders")
    assert folder["Name"] == "Movies"
    return folder


folder = movies()
library = folder["LibraryOptions"]
assert library["PathInfos"] == [{"Path": "/srv/movies"}]
assert not library["EnableRealtimeMonitor"]
library["EnableRealtimeMonitor"] = True
library["TypeOptions"][0]["ImageFetchers"] = ["TheMovieDb"]
api(
    "/Library/VirtualFolders/LibraryOptions",
    {"Id": folder["ItemId"], "LibraryOptions": library},
)
assert "libraries.Movies" in preview()
apply()
updated = movies()["LibraryOptions"]
assert not updated["EnableRealtimeMonitor"]
assert updated["TypeOptions"][0]["ImageFetchers"] == ["TheMovieDb"]


def alice() -> Row:
    return next(user for user in api("/Users") if user["Name"] == "alice")


assert api(plugin)["ReplaceAlbumName"] == replace_album
assert api("/Devices/Options?id=test")["CustomName"] == "Test machine"
assert any(key["AppName"] == "Example" for key in api("/Auth/Keys")["Items"])
task = next(
    task for task in api("/ScheduledTasks") if task["Key"] == "DeleteCacheFiles"
)
assert task["Triggers"] == [{"Type": "DailyTrigger", "TimeOfDayTicks": 108000000000}]
user = alice()
assert api(f"/DisplayPreferences/usersettings?client=Apinix&userId={user['Id']}")[
    "ShowSidebar"
]
assert not user["Policy"]["EnableAllFolders"]
assert user["Policy"]["EnabledFolders"] == [folder["ItemId"]]
assert user["Configuration"]["OrderedViews"] == [folder["ItemId"]]

# A changed credential must not reset an existing account's password.
password_file.write_text(secrets.token_hex())
api(f"/Users/{user['Id']}/Policy", user["Policy"] | {"EnableAllFolders": True})
api(
    f"/Users/Configuration?userId={user['Id']}",
    user["Configuration"]
    | {
        "AudioLanguagePreference": "fra",
        "SubtitleLanguagePreference": "spa",
    },
)
assert "users.alice" in preview()
apply()
user = alice()
assert not user["Policy"]["EnableAllFolders"]
assert user["Configuration"]["AudioLanguagePreference"] == "eng"
assert user["Configuration"]["SubtitleLanguagePreference"] == "spa"
assert api("/Users/AuthenticateByName", {"Username": "alice", "Pw": password})[
    "AccessToken"
]
