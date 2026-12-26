from functools import cache, cached_property
from typing import override

from apinix.choices import choice_names, resolve_choice, resolve_choices
from apinix.collections import Catalog, Lookup, match_rows
from apinix.reconcile import Settings
from apinix.records import mapping, rows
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
            "Named override choices require exactly one Radarr or Sonarr connection"
        )
    server, selector = targets[0]
    if not isinstance(selector, (str, int)):
        raise TypeError("Expected a connection name or integer ID")
    return server, selector


class OverrideRules(HttpCollection):
    @cached_property
    def genres(self) -> dict[str, Settings]:
        """Bind names before matching and reuse the same IDs for writes and readback."""

        @cache
        def names(server: str) -> dict[str, int]:
            media = "movie" if server == "radarr" else "tv"
            path = f"/genres/{media}"
            # Seerr otherwise uses the API user's locale.
            response = self.client.get(path, params={"language": "en"})
            genres = rows(response.raise_for_status().json(), path)
            return choice_names(
                [{"name": row.get("name"), "value": row.get("id")} for row in genres]
            )

        resolved: dict[str, Settings] = {}
        for key, rule in self.model.entries.items():
            genre = rule.get("genre")
            if not isinstance(genre, list) or not any(
                isinstance(v, str) for v in genre
            ):
                continue
            server, _ = rule_server(rule)
            resolved[key] = {"genre": resolve_choice("genre", genre, names(server))}
        return resolved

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
        resolved = {
            key: rule | self.genres.get(key, {}) for key, rule in entries.items()
        }
        return match_rows(self.model, records, resolved, normalize=self.conditions)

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

        entry = resolve_choices(fields, desired | self.genres.get(key, {}), load)
        # Unlike a connection's activeProfileName, the rule stores only the ID.
        entry.pop("profileName", None)
        tags = entry.get("tags")
        if isinstance(tags, list):
            # Seerr's rule editor clears the nullable column with null.
            entry["tags"] = ",".join(map(str, tags)) or None
        return entry
