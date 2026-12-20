from dataclasses import dataclass
from graphlib import TopologicalSorter
from time import sleep

import httpx

from .credentials import Credentials
from .formats import apply_scores, format_settings
from .manifest import Collection
from .profiles import profile_settings
from .providers import provider_settings, select_template
from .reconcile import Settings, differences
from .records import indexed, mapping


def snapshot(client: httpx.Client, collection: Collection) -> dict[str, Settings]:
    # Servarr clears its startup flag before seeding built-in profiles and
    # qualities. An early GET can therefore succeed with an empty list.
    seeded = collection.name in {
        "qualitydefinition",
        "qualityprofile",
        "metadataprofile",
    }
    for delay in (0, 0.25, 0.5, 1, 2, 4):
        if delay:
            sleep(delay)
        response = client.get(collection.path)
        if response.status_code == 503:
            continue
        response.raise_for_status()
        result = indexed(response.json(), collection.identity)
        if result or not seeded:
            return result

    raise ValueError(f"{collection.name}: collection not ready after startup")


type Catalog = dict[str, dict[str, Settings]]


def id_field(field: str) -> str:
    if field.endswith("Names"):
        return field.removesuffix("Names") + "s"
    return field + "Id"


def lookup(catalog: Catalog, target: str, name: str) -> int:
    row = catalog[target].get(name)
    identifier = row.get("id") if row else None
    if type(identifier) is not int:
        raise ValueError(f"Unknown {target}: {name}")
    return identifier


def resolve_references(
    collection: Collection, desired: Settings, catalog: Catalog
) -> Settings:
    result = desired.copy()
    for field, target in collection.references.items():
        if field not in result:
            continue
        wire = id_field(field)
        if wire in result:
            raise ValueError(f"Specify only one of {field} and {wire}")
        value = result.pop(field)
        if isinstance(value, list):
            result[wire] = [lookup(catalog, target, key) for key in value]
        else:
            result[wire] = lookup(catalog, target, str(value))

    if "scores" in result:
        scores = mapping(result.pop("scores"), "scores")
        result["formatItems"] = apply_scores(result, scores, catalog["customformat"])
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
    template: object = None

    def prepare(self, key: str, base: Settings, *, verify: bool = False) -> Settings:
        desired = self.collection.entries[key]
        if self.collection.provider:
            label = f"{self.collection.name}.{key}"
            return provider_settings(
                label, base, desired, self.credentials, verify=verify
            )
        if self.collection.name == "customformat":
            return format_settings(base, desired, self.template)
        if self.collection.template:
            result = profile_settings(base, desired)
            if "scores" in result:
                result["formatItems"] = base.get("formatItems", [])
            return result
        return desired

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
        for key in self.collection.entries:
            label = f"{self.collection.name}.{key}"
            if key not in actual:
                raise ValueError(f"{label}: missing after creation or update")
            fields = self.prepare(key, actual[key], verify=True)
            expected = resolve_references(self.collection, fields, self.catalog)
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
    template = None
    if collection.template and (
        collection.name == "customformat" or collection.entries.keys() - current.keys()
    ):
        response = client.get(collection.template)
        response.raise_for_status()
        template = response.json()

    plan = Plan(collection, [], catalog, credentials, template)
    for key, desired in collection.entries.items():
        label = f"{collection.name}.{key}"
        row = current.get(key)
        if row is None and not collection.create:
            raise ValueError(f"{label}: missing and cannot be created")

        base = row or {collection.identity: key}
        if row is None and collection.template:
            if collection.provider:
                base = select_template(template, desired) | base
            elif collection.name != "customformat":
                base = mapping(template, label) | base
            base.pop("id", None)

        fields = plan.prepare(key, base)
        resolved = resolve_references(collection, fields, catalog)
        # A name replaces the numeric ID in the template or existing row.
        body = base.copy()
        for field in collection.references.keys() & fields.keys():
            body.pop(id_field(field), None)
        body.update(fields)

        if row is None:
            plan.changes.append(Change(key, body))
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
        plan.changes.append(Change(key, body, identifier))

    return plan


def plan_collections(
    client: httpx.Client, collections: list[Collection], credentials: Credentials
) -> list[Plan]:
    models = {collection.name: collection for collection in collections}
    catalog = {name: snapshot(client, model) for name, model in models.items()}
    dependencies = {name: model.dependencies for name, model in models.items()}
    if "importlist" in models and "rootfolder" in models:
        dependencies["importlist"].add("rootfolder")
    order = TopologicalSorter(dependencies).static_order()
    return [
        plan_collection(client, models[name], catalog, credentials) for name in order
    ]
