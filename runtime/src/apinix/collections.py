from dataclasses import dataclass

import httpx

from .manifest import Collection


def existing(client: httpx.Client, collection: Collection) -> set[str]:
    response = client.get(collection.path)
    response.raise_for_status()
    rows = response.json()
    if not isinstance(rows, list):
        raise TypeError(f"{collection.name}: expected an array")

    keys: set[str] = set()
    for row in rows:
        key = row.get(collection.identity) if isinstance(row, dict) else None
        if not isinstance(key, str) or not key or key in keys:
            raise ValueError(
                f"{collection.name}: missing or ambiguous {collection.identity}"
            )
        keys.add(key)
    return keys


@dataclass(frozen=True)
class CreationPlan:
    collection: Collection
    missing: list[str]

    def apply(self, client: httpx.Client) -> None:
        for key in self.missing:
            response = client.post(
                self.collection.path, json={self.collection.identity: key}
            )
            response.raise_for_status()

        if self.missing:
            remaining = set(self.collection.keys) - existing(client, self.collection)
            if remaining:
                raise ValueError(
                    f"{self.collection.name}: missing after creation: {sorted(remaining)}"
                )


def plan_creations(client: httpx.Client, collection: Collection) -> CreationPlan:
    current = existing(client, collection)
    return CreationPlan(
        collection, [key for key in collection.keys if key not in current]
    )
