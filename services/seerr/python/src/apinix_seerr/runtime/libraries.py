from typing import override

from apinix.reconcile import Settings
from apinix.records import indexed
from apinix.resources import HttpCollection


class Libraries(HttpCollection):
    @override
    def match(
        self, records: list[Settings], entries: dict[str, Settings]
    ) -> dict[str, Settings]:
        by_id = indexed(records, "id")
        result = {}
        for key, entry in entries.items():
            label = f"{self.model.name}.{key}"
            if "name" in entry:
                # Duplicate names only matter when selected by name.
                matches = [row for row in records if row.get("name") == entry["name"]]
                if len(matches) != 1:
                    raise ValueError(f"{label}: unknown or ambiguous library name")
                row = matches[0]
            else:
                if key not in by_id:
                    continue
                row = by_id[key]

            if row in result.values():
                raise ValueError(f"{label}: duplicate library selection")
            result[key] = row
        return result

    @override
    def fields(self, key: str, current: Settings | None, desired: Settings) -> Settings:
        # The name selects an existing library and cannot be changed by Seerr.
        return {"enabled": desired["enabled"]}
