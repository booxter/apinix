from dataclasses import dataclass

import httpx

from ..collections import Lookup
from ..credentials import read_secret
from ..manifest import Collection
from ..reconcile import Settings, overlay
from ..records import mapping


@dataclass
class Users:
    client: httpx.Client
    model: Collection

    def read(self) -> object:
        return self.client.get(self.model.path).raise_for_status().json()

    def identifier(self, row: Settings) -> str:
        value = row.get("Id")
        if not isinstance(value, str) or not value:
            raise ValueError("Missing user ID")
        return value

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
        if current is None:
            source = desired.get("passwordFile")
            if not isinstance(source, str):
                raise ValueError(f"{key}: new users require passwordFile")
            fields["Name"] = key
            fields["Password"] = read_secret(source)

        for group in ("policy", "configuration"):
            if group in desired:
                fields[group.capitalize()] = desired[group]
        return fields

    def write(self, current: Settings | None, fields: Settings) -> None:
        if current is None:
            # New accounts have server-provided defaults. Merge the requested
            # restrictions into them before applying personal preferences.
            account = {"Name": fields["Name"], "Password": fields["Password"]}
            response = self.client.post("/Users/New", json=account).raise_for_status()
            current = mapping(response.json(), "new user")

        uid = self.identifier(current)
        for group, path in [
            ("Policy", f"/Users/{uid}/Policy"),
            ("Configuration", f"/Users/Configuration?userId={uid}"),
        ]:
            if group not in fields:
                continue
            previous = mapping(current[group], group)
            updated = overlay(previous, mapping(fields[group], group))
            if updated != previous:
                self.client.post(path, json=updated).raise_for_status()
