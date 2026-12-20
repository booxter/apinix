import json
from urllib.parse import quote

from ..collections import Lookup
from ..credentials import read_secret
from ..reconcile import Settings, overlay
from ..records import mapping, rows
from .resources import Resource


class Plugins(Resource):
    def read(self) -> object:
        response = self.client.get(self.model.path).raise_for_status()
        result = []
        for plugin in rows(response.json(), "plugins"):
            key = self.identifier(plugin)
            desired = self.model.entries.get(key)
            if desired is None or plugin["Status"] in {"Superseded", "Superceded"}:
                continue

            status = plugin["Status"]
            if status == "Restart":
                raise ValueError(
                    f"{key}: restart Jellyfin and reapply to finish plugin changes"
                )
            if status not in {"Active", "Disabled"}:
                raise ValueError(f"{key}: plugin status is {status}")
            plugin["enabled"] = status == "Active"
            if "configurationFile" in desired and plugin["enabled"]:
                path = f"{self.model.path}/{key}/Configuration"
                config = self.client.get(path).raise_for_status()
                plugin["configuration"] = mapping(config.json(), key)
            result.append(plugin)
        return result

    def prepare(
        self,
        key: str,
        current: Settings | None,
        desired: Settings,
        lookup: Lookup,
        *,
        verify: bool,
    ) -> Settings:
        fields: Settings = {}
        name = desired.get("name")
        if current is None:
            if not isinstance(name, str) or name in {"", ".", ".."} or "/" in name:
                raise ValueError(
                    f"{key}: provide a package name to install this plugin"
                )
            fields.update(Id=key, Name=name)
        elif name and name != current["Name"]:
            raise ValueError(f"{key}: installed plugin name does not match")

        if "enabled" in desired:
            fields["enabled"] = desired["enabled"]

        source = desired.get("configurationFile")
        if isinstance(source, str):
            if not desired.get("enabled", (current or {}).get("enabled", True)):
                raise ValueError(f"{key}: enable the plugin before configuring it")
            fields["configuration"] = mapping(json.loads(read_secret(source)), key)
        return fields

    def write(self, current: Settings | None, fields: Settings) -> None:
        if current is None:
            name = quote(str(fields["Name"]), safe="")
            self.client.post(
                f"/Packages/Installed/{name}",
                params={"assemblyGuid": self.identifier(fields)},
            ).raise_for_status()
            return

        path = f"{self.model.path}/{self.identifier(current)}"
        if fields.get("enabled", current["enabled"]) != current["enabled"]:
            action = "Enable" if fields["enabled"] else "Disable"
            self.client.post(f"{path}/{current['Version']}/{action}").raise_for_status()
            return
        if "configuration" in fields:
            body = overlay(
                mapping(current["configuration"], path),
                mapping(fields["configuration"], path),
            )
            self.client.post(f"{path}/Configuration", json=body).raise_for_status()
