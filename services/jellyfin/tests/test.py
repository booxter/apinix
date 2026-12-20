import json
import subprocess
from pathlib import Path
from urllib.request import Request, urlopen

sections = json.loads(Path("/etc/sections.json").read_text())
token = ""


def api(path, data=None):
    headers = {
        "Content-Type": "application/json",
        "Authorization": f'MediaBrowser Client="Test", Device="NixOS", DeviceId="test", Version="1", Token="{token}"',
    }
    body = json.dumps(data).encode() if data is not None else None
    request = Request("http://127.0.0.1:8096" + path, body, headers)
    with urlopen(request, timeout=30) as response:
        return json.loads(response.read() or "null")


def preview():
    return subprocess.check_output(["apinix-jellyfin-preview"], text=True).strip()


def apply():
    subprocess.run(["systemctl", "start", "apinix-jellyfin"], check=True)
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

for name, section in sections.items():
    current = api(section["path"])
    if name == "system":
        current["TrickplayOptions"].update(ProcessThreads=2, TileWidth=8)
    api(section["writePath"], current | section["drift"])

report = preview()
assert "libraries.Movies" in report
assert not api("/Library/VirtualFolders")
for name, section in sections.items():
    assert name + "." in report, report
    assert section["drift"].items() <= api(section["path"]).items(), name

apply()
for name, section in sections.items():
    assert section["managed"].items() <= api(section["path"]).items(), name
options = api("/System/Configuration")["TrickplayOptions"]
assert options["ProcessThreads"] == 4 and options["TileWidth"] == 8
apply()


def movies():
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
