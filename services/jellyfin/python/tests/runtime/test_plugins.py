import json
from pathlib import Path

import pytest
from pytest_httpserver import HTTPServer

from apinix.manifest import Manifest, load_collection
from apinix.reconcile import Settings
from apinix_jellyfin.runtime import run


def plugins(entry: Settings) -> Manifest:
    model = load_collection(
        "plugins",
        {
            "path": "/Plugins",
            "kind": "plugins",
            "identity": "Id",
            "pattern": ".+",
            "create": True,
            "update": True,
            "settings": {
                "type": "object",
                "properties": {"configurationFile": {"secretFor": "configuration"}},
            },
        },
        {"plugin": entry},
    )
    return Manifest([], [model])


@pytest.mark.parametrize("status", ["Superseded", "Superceded"])
def test_old_plugin_versions_do_not_shadow_the_active_version(
    httpserver: HTTPServer, status: str
) -> None:
    httpserver.expect_request("/Plugins").respond_with_json(
        [
            {"Id": "plugin", "Status": status},
            {"Id": "plugin", "Status": "Active"},
        ]
    )
    declaration = plugins({"enabled": True})
    assert run(httpserver.url_for("/"), declaration, "key", None, preview=False) == (
        [],
        [],
    )


def test_plugin_settings_preserve_defaults(
    httpserver: HTTPServer, tmp_path: Path
) -> None:
    source = tmp_path / "options"
    source.write_text(json.dumps({"name": "New"}))
    manifest = plugins({"configurationFile": str(source)})
    httpserver.expect_request("/Plugins").respond_with_json(
        [{"Id": "plugin", "Status": "Active"}]
    )
    path = "/Plugins/plugin/Configuration"
    httpserver.expect_oneshot_request(path, method="GET").respond_with_json(
        {"other": 1}
    )
    updated = {"name": "New", "other": 1}
    httpserver.expect_request(path, method="POST", json=updated).respond_with_data(
        status=204
    )
    httpserver.expect_request(path, method="GET").respond_with_json(updated)
    assert run(httpserver.url_for("/"), manifest, "key", None, preview=False) == (
        ["plugins.plugin"],
        [],
    )


@pytest.mark.parametrize(
    ("status", "action"),
    [(None, "Install"), ("Disabled", "Enable"), ("Active", "Disable")],
)
def test_plugin_lifecycle_requires_restart(
    httpserver: HTTPServer, status: str | None, action: str
) -> None:
    entry = {"Id": "plugin", "Name": "Example", "Version": "1.0"}
    current = [entry | {"Status": status}] if status else []
    httpserver.expect_oneshot_request("/Plugins").respond_with_json(current)
    if action == "Install":
        httpserver.expect_request(
            "/Packages/Installed/Example",
            method="POST",
            query_string={"assemblyGuid": "plugin"},
        ).respond_with_data(status=204)
    else:
        httpserver.expect_request(
            f"/Plugins/plugin/1.0/{action}", method="POST"
        ).respond_with_data(status=204)
    httpserver.expect_request("/Plugins").respond_with_json(
        [entry | {"Status": "Restart"}]
    )
    manifest = plugins({"name": "Example", "enabled": action != "Disable"})
    with pytest.raises(ValueError, match="restart Jellyfin"):
        run(httpserver.url_for("/"), manifest, "key", None, preview=False)
