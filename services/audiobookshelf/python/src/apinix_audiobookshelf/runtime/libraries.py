from typing import override

from apinix.reconcile import Settings
from apinix.records import indexed, rows
from apinix.resources import HttpCollection


def folders(current: Settings, desired: Settings) -> list[Settings]:
    existing = indexed(current["folders"], "fullPath")
    requested = indexed(desired.get("folders", []), "fullPath")
    removed = desired.get("removeFolders", [])
    if not isinstance(removed, list) or requested.keys() & set(removed):
        raise ValueError("Contradictory folder declaration")
    # The server deletes indexed items for every ID missing from the PATCH.
    result = [row for path, row in existing.items() if path not in removed]
    result.extend(row for path, row in requested.items() if path not in existing)
    if not result or any(not row.get("id") for row in existing.values()):
        raise ValueError("Cannot safely update library folders")
    return result


class Libraries(HttpCollection):
    @override
    def read(self) -> list[Settings]:
        entries = super().read()
        owners = {
            folder["fullPath"]: entry["name"]
            for entry in entries
            for folder in rows(entry["folders"], "folders")
        }
        for name, desired in self.model.entries.items():
            if "folders" not in desired:
                continue
            for path in indexed(desired["folders"], "fullPath"):
                if owners.setdefault(path, name) != name:
                    raise ValueError(f"{name}: folder belongs to another library")
        return entries

    @override
    def fields(self, key: str, current: Settings | None, desired: Settings) -> Settings:
        result = super().fields(key, current, desired)
        result.pop("removeFolders", None)
        if current and {"folders", "removeFolders"} & desired.keys():
            result["folders"] = folders(current, desired)
        return result
