from typing import override

import httpx

from apinix.choices import resolve_choices
from apinix.client import connect
from apinix.collections import Catalog, Lookup, match_rows
from apinix.credentials import Embedded, read_secret
from apinix.reconcile import Settings
from apinix.records import mapping, rows
from apinix.resources import HttpCollection

MAX_PORT = 65535
INVENTORIES = {
    "qualityProfiles": ("qualityprofile", "name"),
    "tags": ("tag", "label"),
}


def server_url(settings: Settings) -> str:
    host = settings.get("hostname")
    port = settings.get("port")
    secure = settings.get("useSsl")
    path = settings.get("baseUrl") or ""
    if not isinstance(host, str) or not host or not isinstance(secure, bool):
        raise ValueError("Server lookup requires hostname and useSsl")
    if type(port) is not int or not 0 < port <= MAX_PORT:
        raise ValueError("Server lookup requires a valid port")
    if not isinstance(path, str):
        raise TypeError("Invalid baseUrl for server lookup")
    return str(
        httpx.URL(
            scheme="https" if secure else "http",
            host=host,
            port=port,
            path="/" + path.strip("/"),
        )
    )


def inventory(source: str, current: Settings, planned: Settings) -> list[Settings]:
    if source not in INVENTORIES:
        raise ValueError(f"Unsupported choice source: {source}")
    endpoint, label = INVENTORIES[source]
    settings = current | planned
    if "apiKeyFile" in planned:
        token = read_secret(planned["apiKeyFile"])
    else:
        # Never send a saved key to a different destination.
        if any(
            settings.get(name) != current.get(name)
            for name in ("hostname", "port", "useSsl", "baseUrl")
        ):
            raise ValueError("Supply an API key for lookup on a new server")
        token = current.get("apiKey")
    if not isinstance(token, str) or not token:
        raise ValueError("Server lookup requires an API key")
    # Seerr's connection test caches profiles even after the target IDs change.
    try:
        with connect(server_url(settings), {"X-Api-Key": token}) as client:
            response = client.get(f"/api/v3/{endpoint}").raise_for_status()
    except (httpx.HTTPError, httpx.InvalidURL, UnicodeError):
        raise ValueError(f"Could not read {source} from the server") from None
    return [
        {"name": row.get(label), "value": row.get("id")}
        for row in rows(response.json(), source)
    ]


class Connections(HttpCollection):
    @override
    def resolve_choices(
        self,
        key: str,
        current: Settings | None,
        desired: Settings,
        _catalog: Catalog,
        /,
    ) -> Settings:
        fields = mapping(self.model.entry_schema(key)["properties"], key)
        entry = desired.copy()
        if "apiKeyFile" in entry:
            # Use the same key for lookup and the subsequent write.
            entry["apiKeyFile"] = Embedded(read_secret(entry["apiKeyFile"]))

        def load(source: str) -> list[Settings]:
            return inventory(source, current or {}, entry)

        return resolve_choices(fields, entry, load)


def rule_server(rule: Settings) -> tuple[str, str | int]:
    targets = [
        (server, rule[field])
        for server in ("radarr", "sonarr")
        for field in (server, f"{server}ServiceId")
        if field in rule
    ]
    if len(targets) != 1:
        raise ValueError(
            "Named override actions require exactly one Radarr or Sonarr connection"
        )
    server, selector = targets[0]
    if not isinstance(selector, (str, int)):
        raise TypeError("Expected a connection name or integer ID")
    return server, selector


def rule_conditions(rule: Settings) -> Settings:
    users = rule.get("users")
    if isinstance(users, str) and users:
        # Seerr tests membership, so the order of IDs is immaterial.
        return rule | {"users": [int(value) for value in users.split(",")]}
    return rule | {"users": users or None}


class OverrideRules(HttpCollection):
    @override
    def match(
        self, records: list[Settings], entries: dict[str, Settings]
    ) -> dict[str, Settings]:
        return match_rows(self.model, records, entries, normalize=rule_conditions)

    @override
    def prepare(
        self,
        key: str,
        current: Settings | None,
        desired: Settings,
        lookup: Lookup,
        *,
        verify: bool,
    ) -> Settings:
        fields = super().prepare(key, current, desired, lookup, verify=verify)
        users = fields.get("users")
        # New users may still await IDs during preview. Encode only real IDs.
        if isinstance(users, list) and all(isinstance(user, int) for user in users):
            fields["users"] = ",".join(map(str, users)) or None
        return fields

    @override
    def resolve_choices(
        self,
        key: str,
        _current: Settings | None,
        desired: Settings,
        catalog: Catalog,
        /,
    ) -> Settings:
        fields = mapping(self.model.entry_schema(key)["properties"], key)

        def load(source: str) -> list[Settings]:
            server, selector = rule_server(desired)
            return inventory(source, *catalog.settings(server, selector))

        entry = resolve_choices(fields, desired, load)
        # Unlike a connection's activeProfileName, the rule stores only the ID.
        entry.pop("profileName", None)
        tags = entry.get("tags")
        if isinstance(tags, list):
            # Seerr's rule editor clears the nullable column with null.
            entry["tags"] = ",".join(map(str, tags)) or None
        return entry
