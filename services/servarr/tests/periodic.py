import subprocess
from pathlib import Path

from service import client, wait_until

key = Path("/run/key")
api = client("http://127.0.0.1:7878/api/v3/config/")
api.headers["X-Api-Key"] = key.read_text().strip()
initial = api.get("ui").json()
assert initial["enableColorImpairedMode"]


def change_ui() -> None:
    current = api.get("ui").json()
    current["enableColorImpairedMode"] = False
    current["showRelativeDates"] = not initial["showRelativeDates"]
    api.put(f"ui/{current['id']}", json=current)


def corrected() -> bool:
    actual = api.get("ui").json()
    if not actual["enableColorImpairedMode"]:
        return False
    assert actual["showRelativeDates"] != initial["showRelativeDates"]
    return True


def failed() -> bool:
    result = subprocess.run(
        [
            "/run/current-system/sw/bin/systemctl",
            "is-failed",
            "--quiet",
            "apinix-radarr",
        ],
        check=False,
    )
    return result.returncode == 0


change_ui()
wait_until(corrected)

# A missing credential must delay correction until the next successful run.
saved = key.rename("/run/saved-key")
wait_until(failed)
change_ui()
assert not api.get("ui").json()["enableColorImpairedMode"]
saved.rename(key)
wait_until(corrected)
