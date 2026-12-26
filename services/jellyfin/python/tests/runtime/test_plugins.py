import json
from pathlib import Path

import pytest
from pytest_httpserver import HTTPServer
from werkzeug.wrappers import Request, Response

from apinix.manifest import Manifest, load_collection
from apinix.reconcile import Settings
from apinix_http import replace_json, serve_json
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


def test_package_name_only_matters_for_installation(httpserver: HTTPServer) -> None:
    httpserver.expect_request("/Plugins").respond_with_json(
        [{"Id": "plugin", "Name": "LanguageTags", "Status": "Active"}]
    )
    manifest = plugins({"name": "Language Tags"})
    url = httpserver.url_for("/")
    assert run(url, manifest, "key", None, preview=False) == ([], [])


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
    options: Settings = {"other": 1}

    serve_json(httpserver, path, options)
    httpserver.expect_oneshot_request(path, method="POST").respond_with_handler(
        replace_json(options)
    )
    url = httpserver.url_for("/")
    assert run(url, manifest, "key", None, preview=False) == (["plugins.plugin"], [])
    assert options == {"name": "New", "other": 1}
    assert run(url, manifest, "key", None, preview=False) == ([], [])


@pytest.mark.parametrize(
    ("status", "action"),
    [(None, "Install"), ("Disabled", "Enable"), ("Active", "Disable")],
)
def test_plugin_lifecycle_requires_restart(
    httpserver: HTTPServer, status: str | None, action: str
) -> None:
    entry = {"Id": "plugin", "Name": "Example", "Version": "1.0"}
    current = [entry | {"Status": status}] if status else []

    def require_restart(_: Request) -> Response:
        current[:] = [entry | {"Status": "Restart"}]
        return Response(status=204)

    serve_json(httpserver, "/Plugins", current)
    if action == "Install":
        httpserver.expect_oneshot_request(
            "/Packages/Installed/Example",
            method="POST",
            query_string={"assemblyGuid": "plugin"},
        ).respond_with_handler(require_restart)
    else:
        httpserver.expect_oneshot_request(
            f"/Plugins/plugin/1.0/{action}", method="POST"
        ).respond_with_handler(require_restart)
    manifest = plugins({"name": "Example", "enabled": action != "Disable"})
    with pytest.raises(ValueError, match="restart Jellyfin"):
        run(httpserver.url_for("/"), manifest, "key", None, preview=False)
