from typing import override

from apinix.choices import resolve_choices
from apinix.collections import Catalog, Lookup, match_rows
from apinix.reconcile import Settings
from apinix.records import mapping
from apinix.resources import HttpCollection

from .connections import inventory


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


class OverrideRules(HttpCollection):
    def conditions(self, rule: Settings) -> Settings:
        # Seerr tests membership in comma-separated lists of IDs.
        result = rule.copy()
        for field in self.model.spec["unorderedIdentity"]:
            value = rule.get(field)
            if isinstance(value, str) and value:
                value = [int(item) for item in value.split(",")]
            result[field] = value or None
        return result

    @override
    def match(
        self, records: list[Settings], entries: dict[str, Settings]
    ) -> dict[str, Settings]:
        return match_rows(self.model, records, entries, normalize=self.conditions)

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
        for field in self.model.spec["unorderedIdentity"]:
            values = fields.get(field)
            # New users may still await IDs during preview. Encode only real IDs.
            if isinstance(values, list) and all(isinstance(v, int) for v in values):
                fields[field] = ",".join(map(str, values)) or None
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
