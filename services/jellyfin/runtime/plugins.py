import json
from typing import override
from urllib.parse import quote

from ..reconcile import Settings, overlay
from ..records import mapping
from ..resources import HttpCollection


class Plugins(HttpCollection):
    @override
    def validate(self) -> None:
        # Installation and activation are commands, with no ordinary row write.
        if (
            self.model.insert
            or self.model.write
            or self.model.parts
            or self.model.children
            or self.model.variant
            or self.model.identity != "Id"
        ):
            raise ValueError("Incompatible plugin lifecycle")

    @override
    def read(self) -> list[Settings]:
        result = []
        for plugin in super().read():
            key = str(self.identifier(plugin))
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

    @override
    def fields(self, key: str, current: Settings | None, desired: Settings) -> Settings:
        fields = super().fields(key, current, desired)
        name = fields.pop("name", None)
        if current is None:
            if not isinstance(name, str) or name in {"", ".", ".."} or "/" in name:
                raise ValueError(
                    f"{key}: provide a package name to install this plugin"
                )
            fields["Name"] = name
        elif name and name != current["Name"]:
            raise ValueError(f"{key}: installed plugin name does not match")

        configuration = fields.get("configuration")
        if isinstance(configuration, str):
            if not desired.get("enabled", (current or {}).get("enabled", True)):
                raise ValueError(f"{key}: enable the plugin before configuring it")
            fields["configuration"] = mapping(json.loads(configuration), key)
        return fields

    @override
    def write(self, current: Settings | None, fields: Settings) -> None:
        if current is None:
            name = quote(str(fields["Name"]), safe="")
            self.client.post(
                f"/Packages/Installed/{name}",
                params={"assemblyGuid": str(self.identifier(fields))},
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
