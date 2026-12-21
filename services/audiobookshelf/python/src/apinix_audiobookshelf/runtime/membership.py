from typing import override

from apinix.operations import bind_path
from apinix.reconcile import Settings
from apinix.records import rows
from apinix.resources import HttpCollection


class Membership(HttpCollection):
    @property
    def field(self) -> str:
        return "books" if self.model.name == "collections" else "items"

    @override
    def read(self) -> list[Settings]:
        entries = super().read()
        for entry in entries:
            members = rows(entry[self.field], self.field)
            if self.field == "books":
                entry[self.field] = [book["id"] for book in members]
            else:
                entry[self.field] = [
                    {
                        key: item[key]
                        for key in ("libraryItemId", "episodeId")
                        if item.get(key)
                    }
                    for item in members
                ]
        return entries

    @override
    def write(self, current: Settings | None, fields: Settings) -> None:
        if current and self.field in fields:
            self.sync_members(current, fields[self.field])
        # PATCH sets order after the membership endpoints have run.
        super().write(current, fields)

    def sync_members(self, current: Settings, desired: object) -> None:
        previous = current[self.field]
        if not isinstance(previous, list) or not isinstance(desired, list):
            raise TypeError("Expected member lists")
        base = bind_path(self.model.path + "/{id}/batch/", self.identifier(current))
        # Adding first keeps a playlist alive when replacing all its items.
        changes = {
            "add": [item for item in desired if item not in previous],
            "remove": [item for item in previous if item not in desired],
        }
        for action, members in changes.items():
            if members:
                payload = {self.field: members}
                self.client.post(base + action, json=payload).raise_for_status()
