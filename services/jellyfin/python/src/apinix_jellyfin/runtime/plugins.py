import json
from typing import override
from urllib.parse import quote

from apinix.collections import Catalog, Deferral
from apinix.manifest import RestartRequiredError
from apinix.operations import Write
from apinix.reconcile import Settings, overlay
from apinix.records import mapping
from apinix.resources import HttpCollection
from apinix_jellyfin.shared import PluginStatus

PENDING_RESTART = Deferral("pending restart", restart=True)


def enabled(key: str, status: object) -> bool:
    if status not in (PluginStatus.ACTIVE, PluginStatus.DISABLED):
        raise ValueError(f"{key}: plugin status is {status}")
    return status == PluginStatus.ACTIVE


def command(path: str, current: Settings | None, fields: Settings) -> Write:
    # Issue one command at a time. A restart can separate any two transitions.
    if current is None:
        name = quote(str(fields["Name"]), safe="")
        return Write(
            {
                "method": "POST",
                "path": f"/Packages/Installed/{name}",
                "query": {"assemblyGuid": "Id"},
                "project": {},
            }
        )
    if fields.get("enabled", current["enabled"]) != current["enabled"]:
        action = "Enable" if fields["enabled"] else "Disable"
        return Write(
            {
                "method": "POST",
                "path": f"{path}/{current['Version']}/{action}",
                "project": {},
            }
        )
    return Write(
        {"method": "POST", "path": f"{path}/Configuration", "body": "configuration"}
    )


class Plugins(HttpCollection):
    # Installation and activation are commands, with no ordinary row write.
    custom_writes = True

    @override
    def validate(self) -> None:
        super().validate()
        if self.model.spec.get("fieldLayout") or self.model.spec["identity"] != "Id":
            raise ValueError("Incompatible plugin lifecycle")

    @override
    def read(self) -> list[Settings]:
        result = []
        for plugin in super().read():
            key = str(self.identifier(plugin))
            desired = self.model.entries.get(key)
            if desired is None or plugin["Status"] in {
                PluginStatus.SUPERSEDED,
                PluginStatus.SUPERCEDED,
            }:
                continue

            result.append(plugin)
            if plugin["Status"] == PluginStatus.RESTART:
                continue
            plugin["enabled"] = enabled(key, plugin["Status"])
            if "configurationFile" in desired and plugin["enabled"]:
                path = f"{self.model.spec['path']}/{key}/Configuration"
                config = self.client.get(path).raise_for_status()
                plugin["configuration"] = mapping(config.json(), key)
        return result

    @override
    def deferral(self, key: str, catalog: Catalog) -> Deferral | None:
        plugin = catalog.rows[self.model.name].get(key)
        if plugin is not None and plugin["Status"] == PluginStatus.RESTART:
            return PENDING_RESTART
        return None

    @override
    def fields(self, key: str, current: Settings | None, desired: Settings) -> Settings:
        # A command may have moved the plugin into Restart during apply.
        if current and current["Status"] == PluginStatus.RESTART:
            raise RestartRequiredError(
                f"{key}: restart Jellyfin and reapply to finish plugin changes"
            )
        fields = super().fields(key, current, desired)
        name = fields.pop("name", None)
        if current is None:
            if not isinstance(name, str) or name in {"", ".", ".."} or "/" in name:
                raise ValueError(
                    f"{key}: provide a package name to install this plugin"
                )
            fields["Name"] = name

        configuration = fields.get("configuration")
        if isinstance(configuration, str):
            if not desired.get("enabled", (current or {}).get("enabled", True)):
                raise ValueError(f"{key}: enable the plugin before configuring it")
            fields["configuration"] = mapping(json.loads(configuration), key)
        return fields

    @override
    def write(self, current: Settings | None, fields: Settings) -> None:
        path = f"{self.model.spec['path']}/{self.identifier(current or fields)}"
        operation = command(path, current, fields)
        operation.send(self.client, overlay(current or {}, fields))


class ScheduledTasks(HttpCollection):
    @override
    def deferral(self, key: str, catalog: Catalog) -> Deferral | None:
        provider = self.model.entries[key].get("providedByPlugin")
        if not isinstance(provider, str):
            return None

        plugin = catalog.rows["plugins"].get(provider)
        if plugin and plugin["Status"] == PluginStatus.DISABLED:
            desired = catalog.resources["plugins"].model.entries[provider]
            if not desired.get("enabled"):
                raise ValueError(f"{key}: enable the plugin providing this task")

        missing = key not in catalog.rows[self.model.name]
        if missing and (plugin is None or plugin["Status"] != PluginStatus.ACTIVE):
            return PENDING_RESTART
        return None

    @override
    def fields(self, key: str, current: Settings | None, desired: Settings) -> Settings:
        fields = super().fields(key, current, desired)
        fields.pop("providedByPlugin", None)
        return fields
