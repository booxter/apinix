from typing import override

from apinix.reconcile import Settings
from apinix.records import indexed, rows
from apinix.resources import HttpCollection


def paths(entry: Settings) -> set[str]:
    return set(indexed(entry["folders"], "fullPath"))


class Libraries(HttpCollection):
    @override
    def read(self) -> list[Settings]:
        entries = super().read()
        by_name = indexed(entries)
        owners = {
            folder["fullPath"]: entry["name"]
            for entry in entries
            for folder in rows(entry["folders"], "folders")
        }
        for name, desired in self.model.entries.items():
            if "folders" not in desired:
                continue
            requested = paths(desired)
            if name in by_name and not requested <= paths(by_name[name]):
                raise ValueError(f"{name}: cannot replace existing library folders")
            for path in requested:
                if owners.setdefault(path, name) != name:
                    raise ValueError(f"{name}: folder belongs to another library")
        return entries
