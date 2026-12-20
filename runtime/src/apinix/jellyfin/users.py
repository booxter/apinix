from collections.abc import Iterator
from dataclasses import dataclass
from urllib.parse import quote

import httpx

from ..collections import Lookup
from ..credentials import read_secret
from ..manifest import Collection
from ..reconcile import Settings, overlay
from ..records import mapping, rows


def views(settings: Settings) -> Iterator[tuple[str, str, Settings]]:
    for client, entries in mapping(
        settings.get("displayPreferences", {}), "displayPreferences"
    ).items():
        for view, values in mapping(entries, client).items():
            if view in {"", ".", ".."} or "/" in view:
                raise ValueError("Invalid display preference ID")
            yield client, view, mapping(values, view)


def view_path(view: str) -> str:
    return "/DisplayPreferences/" + quote(view, safe="")


@dataclass
class Users:
    client: httpx.Client
    model: Collection

    def read(self) -> object:
        response = self.client.get(self.model.path).raise_for_status()
        accounts = rows(response.json(), "users")
        for user in accounts:
            entry = self.model.entries.get(str(user["Name"]), {})
            preferences: dict[str, Settings] = {}
            for client, view, _ in views(entry):
                params = {"client": client, "userId": self.identifier(user)}
                result = self.client.get(
                    view_path(view), params=params
                ).raise_for_status()
                preferences.setdefault(client, {})[view] = result.json()
            user["displayPreferences"] = preferences
        return accounts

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
        if "displayPreferences" in desired:
            fields["displayPreferences"] = desired["displayPreferences"]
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
        for client, view, desired in views(fields):
            params = {"client": client, "userId": uid}
            path = view_path(view)
            response = self.client.get(path, params=params).raise_for_status()
            live = mapping(response.json(), view)
            updated = overlay(live, desired)
            if live != updated:
                self.client.post(path, params=params, json=updated).raise_for_status()
