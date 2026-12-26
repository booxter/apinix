from pathlib import Path
from stat import S_IMODE

from service import client, run

key = Path("/var/lib/apinix-aurral-setup/api-key")
assert S_IMODE(key.stat().st_mode) == 0o600
api = client("http://127.0.0.1:3001/api")
api.headers["X-Api-Key"] = key.read_text().strip()

users = api.get("users").json()
assert len(users) == 2
(listener,) = [user for user in users if user["username"] == "listener"]
assert listener["status"] == "disabled"
assert listener["permissions"]["addAlbum"] is False

plugins = api.get("plugins").json()["plugins"]
(lidarr,) = [plugin for plugin in plugins if plugin["id"] == "lidarr"]
assert lidarr["priority"] == 12
assert lidarr["settings"]["apiKey"] == Path("/run/password").read_text().strip()

run("systemctl", "restart", "aurral")
run("systemctl", "start", "apinix-aurral")
assert "No changes" in run("apinix-aurral-preview")
