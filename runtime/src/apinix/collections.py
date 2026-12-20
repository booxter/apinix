from dataclasses import dataclass
from graphlib import TopologicalSorter

import httpx

from .credentials import Credentials
from .manifest import Collection, mapping
from .profiles import profile_settings
from .providers import provider_settings, select_template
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


type Catalog = dict[str, dict[str, Settings]]


def resolve_references(
    collection: Collection, desired: Settings, catalog: Catalog
) -> Settings:
    result = desired.copy()
    for field, target in collection.references.items():
        if field not in result:
            continue
        if field + "Id" in result:
            raise ValueError(f"Specify only one of {field} and {field}Id")
        name = str(result.pop(field))
        row = catalog[target].get(name)
        if row is None or type(row.get("id")) is not int:
            raise ValueError(f"Unknown {target}: {name}")
        result[field + "Id"] = row["id"]
    return result


@dataclass(frozen=True)
class Change:
    key: str
    body: Settings
    identifier: int | None = None


@dataclass(frozen=True)
class Plan:
    collection: Collection
    changes: list[Change]
    catalog: Catalog
    credentials: Credentials

    def apply(self, client: httpx.Client) -> None:
        if not self.changes:
            return

        path = self.collection.path
        for change in self.changes:
            body = resolve_references(self.collection, change.body, self.catalog)
            if change.identifier is None:
                response = client.post(path, json=body)
            else:
                response = client.put(f"{path}/{change.identifier}", json=body)
            response.raise_for_status()

        actual = snapshot(client, self.collection)
        self.catalog[self.collection.name] = actual
        for key, desired in self.collection.entries.items():
            label = f"{self.collection.name}.{key}"
            if key not in actual:
                raise ValueError(f"{label}: missing after creation or update")
            expected = resolve_references(self.collection, desired, self.catalog)
            if self.collection.provider:
                expected = provider_settings(
                    label, actual[key], expected, self.credentials, verify=True
                )
            elif self.collection.template:
                expected = profile_settings(actual[key], expected)
            remaining = differences(actual[key], expected)
            if remaining:
                raise ValueError(
                    f"{label}: settings differ after update: {', '.join(remaining)}"
                )


def plan_collection(
    client: httpx.Client,
    collection: Collection,
    catalog: Catalog,
    credentials: Credentials,
) -> Plan:
    current = catalog[collection.name]
    changes = []
    template = None
    for key, desired in collection.entries.items():
        label = f"{collection.name}.{key}"
        row = current.get(key)
        if row is None and not collection.create:
            raise ValueError(f"{label}: missing and cannot be created")

        base = row or {collection.identity: key}
        if collection.template and row is None:
            if template is None:
                response = client.get(collection.template)
                response.raise_for_status()
                template = response.json()
            if collection.provider:
                base = select_template(template, desired) | base
            else:
                base = mapping(template, label) | base
            base.pop("id", None)

        if collection.provider:
            fields = provider_settings(label, base, desired, credentials)
        elif collection.template:
            fields = profile_settings(base, desired)
        else:
            fields = desired
        resolved = resolve_references(collection, fields, catalog)
        # A name replaces the numeric ID in the template or existing row.
        body = base.copy()
        for field in collection.references.keys() & fields.keys():
            body.pop(field + "Id", None)
        body.update(fields)

        if row is None:
            changes.append(Change(key, body))
            # A planned creation has no server ID until its collection is applied.
            current[key] = {"id": -1}
            continue

        if not differences(row, resolved):
            continue
        if not collection.update:
            raise ValueError(f"{label}: updates are unsupported")
        identifier = row.get("id")
        if type(identifier) is not int:
            raise ValueError(f"{label}: missing resource ID")
        changes.append(Change(key, body, identifier))

    return Plan(collection, changes, catalog, credentials)


def plan_collections(
    client: httpx.Client, collections: list[Collection], credentials: Credentials
) -> list[Plan]:
    models = {collection.name: collection for collection in collections}
    catalog = {name: snapshot(client, model) for name, model in models.items()}
    dependencies = {
        name: set(model.references.values()) & models.keys()
        for name, model in models.items()
    }
    if "importlist" in models and "rootfolder" in models:
        dependencies["importlist"].add("rootfolder")
    order = TopologicalSorter(dependencies).static_order()
    return [
        plan_collection(client, models[name], catalog, credentials) for name in order
    ]
