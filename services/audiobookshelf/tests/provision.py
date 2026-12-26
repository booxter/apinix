from pathlib import Path
from stat import S_IMODE

from service import client, run

key = Path("/var/lib/apinix-audiobookshelf-setup/api-key")
assert S_IMODE(key.stat().st_mode) == 0o600
api = client("http://127.0.0.1:8000/api")
api.headers["Authorization"] = f"Bearer {key.read_text().strip()}"

users = api.get("users").json()["users"]
(listener,) = [user for user in users if user["username"] == "listener"]
assert not listener["permissions"]["accessAllLibraries"]
assert len(listener["librariesAccessible"]) == 1
assert len(api.get("api-keys").json()["apiKeys"]) == 2
reader = Path("/var/lib/apinix-audiobookshelf/keys/reader")
assert S_IMODE(reader.stat().st_mode) == 0o600
assert "No changes" in run("apinix-audiobookshelf-preview")
