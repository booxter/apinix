# ruff: noqa: F821
# The NixOS test driver provides machine and subtest.
import json
import shlex

url = "http://127.0.0.1:8787/api/v3/config/mediamanagement"
curl = ["curl", "-fsS", "-H", "X-Api-Key: apinix-radarr-test-key"]


def read_settings():
    return json.loads(machine.succeed(shlex.join([*curl, url])))


def assert_managed(settings):
    assert settings["copyUsingHardlinks"] is False
    assert settings["recycleBinCleanupDays"] == 17


with subtest("boot applies the declared settings"):
    machine.wait_for_unit("multi-user.target")
    settings = read_settings()
    assert_managed(settings)

with subtest("a second run leaves the server converged"):
    machine.succeed("systemctl start apinix-radarr")
    assert machine.succeed("apinix-radarr-preview").strip() == "No changes"
    assert read_settings() == settings

with subtest("preview detects drift without writing"):
    settings["copyUsingHardlinks"] = True
    settings["minimumFreeSpaceWhenImporting"] = 321
    target = f"{url}/{settings['id']}"
    machine.succeed(
        shlex.join([*curl, "-X", "PUT", "--json", json.dumps(settings), target])
    )
    assert "copyUsingHardlinks" in machine.succeed("apinix-radarr-preview")
    assert read_settings()["copyUsingHardlinks"] is True

with subtest("reconciliation preserves unmanaged changes"):
    machine.succeed("systemctl start apinix-radarr")
    settings = read_settings()
    assert_managed(settings)
    assert settings["minimumFreeSpaceWhenImporting"] == 321

with subtest("Radarr persists both settings across restart"):
    machine.succeed("systemctl restart radarr")
    machine.wait_until_succeeds(shlex.join([*curl, url]))
    assert read_settings() == settings
