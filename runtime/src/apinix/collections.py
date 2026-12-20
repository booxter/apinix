from dataclasses import dataclass

import httpx

from .manifest import Collection
from .reconcile import Settings, differences


def indexed(rows: object, identity: str) -> dict[str, Settings]:
    if not isinstance(rows, list):
        raise TypeError("Expected an array of resources")

    result = {}
    for row in rows:
        key = row
        for part in identity.split("."):
            key = key.get(part) if isinstance(key, dict) else None
        if not isinstance(key, str) or not key or key in result:
            raise ValueError(f"Missing or ambiguous {identity}")
        result[key] = row
    return result


def snapshot(client: httpx.Client, collection: Collection) -> dict[str, Settings]:
    response = client.get(collection.path)
    response.raise_for_status()
    return indexed(response.json(), collection.identity)


@dataclass(frozen=True)
class Change:
    key: str
    body: Settings
    identifier: int | None = None


@dataclass(frozen=True)
class Plan:
    collection: Collection
    changes: list[Change]

    def apply(self, client: httpx.Client) -> None:
        if not self.changes:
            return

        path = self.collection.path
        for change in self.changes:
            if change.identifier is None:
                response = client.post(path, json=change.body)
            else:
                response = client.put(f"{path}/{change.identifier}", json=change.body)
            response.raise_for_status()

        actual = snapshot(client, self.collection)
        for key, desired in self.collection.entries.items():
            label = f"{self.collection.name}.{key}"
            if key not in actual:
                raise ValueError(f"{label}: missing after creation or update")
            remaining = differences(actual[key], desired)
            if remaining:
                raise ValueError(
                    f"{label}: settings differ after update: {', '.join(remaining)}"
                )


def plan_collection(client: httpx.Client, collection: Collection) -> Plan:
    current = snapshot(client, collection)
    changes = []
    for key, desired in collection.entries.items():
        label = f"{collection.name}.{key}"
        row = current.get(key)
        if row is None:
            if not collection.create:
                raise ValueError(f"{label}: missing and cannot be created")
            changes.append(Change(key, {collection.identity: key, **desired}))
            continue

        if not differences(row, desired):
            continue
        if not collection.update:
            raise ValueError(f"{label}: updates are unsupported")
        identifier = row.get("id")
        if type(identifier) is not int:
            raise ValueError(f"{label}: missing resource ID")
        changes.append(Change(key, row | desired, identifier))

    return Plan(collection, changes)
