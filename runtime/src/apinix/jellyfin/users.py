from collections.abc import Iterator
from urllib.parse import quote

from ..reconcile import Settings, overlay
from ..records import mapping, rows
from ..resources import HttpCollection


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


class Users(HttpCollection):
    def read(self) -> list[Settings]:
        accounts = rows(super().read(), "users")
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

    def write_extra(self, current: Settings, fields: Settings) -> None:
        uid = self.identifier(current)
        for client, view, desired in views(fields):
            params = {"client": client, "userId": uid}
            path = view_path(view)
            response = self.client.get(path, params=params).raise_for_status()
            live = mapping(response.json(), view)
            updated = overlay(live, desired)
            if live != updated:
                self.client.post(path, params=params, json=updated).raise_for_status()
