from collections.abc import Callable, Iterable
from copy import deepcopy
from dataclasses import dataclass
from dataclasses import field as data_field
from graphlib import TopologicalSorter
from typing import Protocol

from .client import MissingResourceError, retry_read
from .manifest import (
    Collection,
    RestartRequiredError,
    identity_values,
    reference_parent,
)
from .reconcile import Settings, differences
from .records import indexed, mapping, rows

type Identifier = int | str


@dataclass(frozen=True)
class PendingReference:
    resource: str
    key: str


type Lookup = Callable[[str, str], Identifier | PendingReference]


@dataclass(frozen=True)
class Deferral:
    reason: str
    restart: bool = False


class CollectionResource(Protocol):
    model: Collection

    def read(self) -> object: ...

    def match(
        self, records: list[Settings], entries: dict[str, Settings]
    ) -> dict[str, Settings]:
        """Index live rows after resolving references in composite identities."""
        identity = self.model.spec["identity"]
        if isinstance(identity, str):
            return indexed(records, identity)
        return match_rows(self.model, records, entries)

    def identifier(self, row: Settings) -> Identifier: ...
    def write(self, current: Settings | None, fields: Settings) -> None: ...
    def remove(self, row: Settings) -> None: ...
    def deferral(self, _key: str, _catalog: "Catalog", /) -> Deferral | None:
        return None

    def resolve_choices(
        self,
        _key: str,
        _current: Settings | None,
        desired: Settings,
        _catalog: "Catalog",
        /,
    ) -> Settings:
        """Bind live choices once, before resolving pending local references."""
        return desired

    def prepare(
        self,
        key: str,
        current: Settings | None,
        desired: Settings,
        lookup: Lookup,
        *,
        verify: bool,
    ) -> Settings:
        """Return managed fields for an update or the complete new row."""
        ...


@dataclass
class Catalog:
    resources: dict[str, CollectionResource]
    rows: dict[str, dict[str, Settings]]
    planned: dict[str, dict[str, Settings]] = data_field(
        default_factory=dict, repr=False
    )

    def settings(self, target: str, selector: str | int) -> tuple[Settings, Settings]:
        """Return the saved row and planned declaration separately during planning."""
        resource = self.resources[target]
        rows = self.rows[target]
        if isinstance(selector, str):
            key = selector
        else:
            matches = [
                key for key, row in rows.items() if resource.identifier(row) == selector
            ]
            if len(matches) != 1:
                raise ValueError(f"Unknown or ambiguous {target} ID")
            key = matches[0]

        self.preview(target, key)
        return rows.get(key, {}), self.planned[target].get(key, {})

    def lookup(self, target: str, key: str) -> Identifier:
        if self.resources[target].model.absent(key):
            raise ValueError(f"Reference to removed {target}.{key}")
        row = self.rows[target].get(key)
        if row is None:
            raise MissingResourceError(f"Unknown {target}: {key}")
        return self.resources[target].identifier(row)

    def preview(self, target: str, key: str) -> Identifier | PendingReference:
        # Only planning can refer to a row before the server assigns its ID.
        model = self.resources[target].model
        if model.absent(key):
            raise ValueError(f"Reference to removed {target}.{key}")
        if (
            key not in self.rows[target]
            and model.spec["create"]
            and key in model.entries
        ):
            return PendingReference(target, key)
        return self.lookup(target, key)


def resolve_references(
    collection: Collection, desired: Settings, lookup: Lookup
) -> Settings:
    result = deepcopy(desired)
    for path, ref in collection.spec.get("references", {}).items():
        parent, field = reference_parent(result, path)
        if field not in parent:
            continue
        wire = ref["field"]
        value = parent.pop(field)
        if ref["many"]:
            if not isinstance(value, list):
                raise TypeError(f"{field}: expected a list")
            parent[wire] = [lookup(ref["resource"], key) for key in value]
        else:
            parent[wire] = lookup(ref["resource"], str(value))

    return result


@dataclass(frozen=True)
class Change:
    key: str
    identifier: Identifier | None


def snapshot(resource: CollectionResource, lookup: Lookup) -> dict[str, Settings]:
    model = resource.model
    records = rows(resource.read(), model.name)
    entries = model.entries
    if isinstance(model.spec["identity"], list):
        entries = {
            key: resolve_references(model, entry, lookup)
            for key, entry in entries.items()
        }
    return resource.match(records, entries)


def match_rows(
    model: Collection,
    available: list[Settings],
    entries: dict[str, Settings],
    *,
    normalize: Callable[[Settings], Settings] | None = None,
) -> dict[str, Settings]:
    # For unnamed rows the declaration key is local. Only explicit identity
    # fields participate in matching, including references resolved to IDs.
    fields = model.spec["identity"]
    if isinstance(fields, str):
        raise TypeError(f"{model.name}: expected a composite identity")
    unordered = frozenset(model.spec.get("unorderedIdentity", []))

    def identity_of(row: Settings) -> Settings:
        # Compare normalized values but keep the original row for updates.
        return identity_values(normalize(row) if normalize else row, fields, unordered)

    result = {}
    seen: list[Settings] = []
    for key, desired in entries.items():
        # A name and a numeric ID can identify the same row after lookup.
        identity = identity_of(desired)
        if identity in seen:
            raise ValueError(f"{model.name}.{key}: duplicate identity")
        seen.append(identity)
        matches = [row for row in available if identity_of(row) == identity]
        if len(matches) > 1:
            raise ValueError(f"{model.name}.{key}: ambiguous identity")
        if matches:
            result[key] = matches[0]
    return result


@dataclass
class Plan:
    resource: CollectionResource
    catalog: Catalog
    entries: dict[str, Settings] = data_field(default_factory=dict)
    changes: list[Change] = data_field(default_factory=list)
    removals: list[str] = data_field(default_factory=list)
    deferred: dict[str, Deferral] = data_field(default_factory=dict)

    @property
    def current(self) -> dict[str, Settings]:
        return self.catalog.rows[self.resource.model.name]

    def resolve_entry(self, key: str, lookup: Lookup) -> Settings:
        # Always resolve a fresh copy. IDs may replace preview placeholders
        # after dependencies are created, including inside provider fields.
        model = self.resource.model
        desired = resolve_references(model, self.entries[key], lookup)
        for ref in model.nested.get(key, []):
            fields = desired
            for parent in ref.parents:
                fields = mapping(fields[parent], parent)
            fields[ref.field] = lookup(ref.resource, ref.name)
        return desired

    def prepare(
        self, key: str, row: Settings | None, lookup: Lookup, *, verify: bool = False
    ) -> Settings:
        spec = self.resource.model.spec
        desired = self.resolve_entry(key, lookup)
        if "remove" in spec:
            desired.pop("absent", None)
        identity = spec["identity"]
        if row is not None and isinstance(identity, list):
            for field in identity:
                desired.pop(field, None)

        return self.resource.prepare(key, row, desired, lookup, verify=verify)

    def refresh(self) -> dict[str, Settings]:
        actual = retry_read(lambda: snapshot(self.resource, self.catalog.lookup))
        self.catalog.rows[self.resource.model.name] = actual
        return actual

    def remove(self) -> None:
        if not self.removals:
            return
        model = self.resource.model
        for key in self.removals:
            self.resource.remove(self.current[key])
        actual = self.refresh()
        if remaining := actual.keys() & set(self.removals):
            raise ValueError(
                f"{model.name}: still present after removal: {sorted(remaining)}"
            )

    def apply(self) -> None:
        if any(wait.restart for wait in self.deferred.values()):
            raise RestartRequiredError("Restart the service and reapply")
        if not self.changes:
            return

        for change in self.changes:
            row = self.current.get(change.key)
            fields = self.prepare(change.key, row, self.catalog.lookup)
            self.resource.write(row, fields)

        self.verify(self.refresh())

    def verify(self, actual: dict[str, Settings]) -> None:
        # A write can change other managed entries in the same collection.
        model = self.resource.model
        for key in self.entries:
            label = f"{model.name}.{key}"
            if key not in actual:
                raise ValueError(f"{label}: missing after creation or update")
            expected = self.prepare(key, actual[key], self.catalog.lookup, verify=True)
            remaining = differences(actual[key], expected)
            if remaining:
                raise ValueError(
                    f"{label}: settings differ after update: {', '.join(remaining)}"
                )


def plan_collection(resource: CollectionResource, catalog: Catalog) -> Plan:
    model = resource.model
    plan = Plan(resource, catalog)
    spec = model.spec
    for key in model.entries:
        label = f"{model.name}.{key}"
        row = plan.current.get(key)
        if model.absent(key):
            if row is not None:
                plan.removals.append(key)
            continue
        if wait := resource.deferral(key, catalog):
            plan.deferred[key] = wait
            continue
        if row is None and not spec["create"]:
            raise MissingResourceError(f"{label}: missing and cannot be created")

        plan.entries[key] = resource.resolve_choices(
            key, row, model.entries[key], catalog
        )
        fields = plan.prepare(key, row, catalog.preview)
        if row is None:
            plan.changes.append(Change(key, None))
        elif differences(row, fields):
            if not spec["update"]:
                raise ValueError(f"{label}: updates are unsupported")
            plan.changes.append(Change(key, resource.identifier(row)))
    return plan


def plan_catalog(resources: Iterable[CollectionResource]) -> tuple[Catalog, list[Plan]]:
    models = {resource.model.name: resource for resource in resources}
    catalog = Catalog(models, {})
    dependencies = {
        name: resource.model.dependencies
        | (models.keys() & resource.model.spec.get("after", []))
        for name, resource in models.items()
    }
    order = TopologicalSorter(dependencies).static_order()
    plans = []
    for name in order:
        resource = models[name]
        catalog.rows[name] = snapshot(resource, catalog.preview)
        plan = plan_collection(resource, catalog)
        catalog.planned[name] = plan.entries
        plans.append(plan)
    return catalog, plans
