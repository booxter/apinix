from typing import override

from apinix.operations import bind_path
from apinix.reconcile import Settings
from apinix.records import mapping, rows
from apinix.resources import HttpCollection


class Membership(HttpCollection):
    @property
    def field(self) -> str:
        return "books" if self.model.name == "collections" else "items"

    def members(self, entry: Settings) -> list[object]:
        members = rows(entry[self.field], self.field)
        if self.field == "books":
            return [book["id"] for book in members]
        return [
            {key: item[key] for key in ("libraryItemId", "episodeId") if item.get(key)}
            for item in members
        ]

    @override
    def read(self) -> list[Settings]:
        entries = super().read()
        for entry in entries:
            entry[self.field] = self.members(entry)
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
        base = bind_path(
            self.model.spec["path"] + "/{id}/batch/", self.identifier(current)
        )
        # Adding first keeps a playlist alive when replacing all its items.
        added = [item for item in desired if item not in previous]
        removed = [item for item in previous if item not in desired]
        if added:
            response = self.client.post(base + "add", json={self.field: added})
            # A batch can succeed with only a subset of the requested books.
            actual = self.members(
                mapping(response.raise_for_status().json(), self.field)
            )
            if any(item not in actual for item in added):
                raise ValueError(f"{self.model.name}: incomplete additions")
        if removed:
            payload = {self.field: removed}
            self.client.post(base + "remove", json=payload).raise_for_status()
