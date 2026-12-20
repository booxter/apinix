"""Reconcile ordered collections whose endpoint accepts one array."""

from dataclasses import dataclass

import httpx

from .client import retry_read
from .collections import match_rows
from .credentials import resolve_secrets
from .manifest import Collection, validate
from .reconcile import Settings, SettingsPlan, overlay, plan_settings
from .records import mapping, rows


@dataclass
class OrderedResource:
    client: httpx.Client
    model: Collection

    def read(self) -> Settings:
        response = retry_read(
            lambda: self.client.get(self.model.path).raise_for_status()
        )
        return {"items": rows(response.json(), self.model.name)}

    def write(self, settings: Settings) -> None:
        if not self.model.write:
            raise ValueError(f"{self.model.name}: missing bulk write")
        spec = self.model.write.spec
        self.client.request(
            spec["method"], spec["path"], json=settings["items"]
        ).raise_for_status()

    def merge(self, current: Settings, desired: Settings) -> Settings:
        # Match again after the server allocates IDs. Preserve the relative
        # order of every undeclared entry after the managed prefix.
        model = self.model
        items = rows(current["items"], model.name)
        entries = {key: mapping(entry, key) for key, entry in desired.items()}
        matches = match_rows(model, items, entries)
        result = []
        for key, fields in entries.items():
            if key not in matches and "onCreate" in model.settings:
                validate(
                    model.settings["onCreate"], fields, f"{model.name}.{key} creation"
                )
            result.append(
                overlay(matches.get(key, {}), resolve_secrets(model.settings, fields))
            )
        result.extend(item for item in items if item not in matches.values())
        return {"items": result}

    def plan(self) -> SettingsPlan:
        return plan_settings(self, dict(self.model.entries), self.merge)
