from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar

import httpx

from .client import connect, retry_read
from .collections import Catalog, Deferral, Lookup, PendingReference, Plan, plan_catalog
from .manifest import Collection, Manifest, Section, reference_parent
from .masked import Credentials
from .ordered import OrderedResource
from .reconcile import Settings, SettingsPlan, overlay, plan_settings
from .records import mapping, merge_lists
from .resources import HttpCollection


@dataclass
class SettingsResource:
    client: httpx.Client
    section: Section
    restart_marker: Path | None = None

    def plan(self, desired: Settings) -> SettingsPlan:
        return plan_settings(self, desired, self.prepare, partial=self.section.partial)

    def resolve(self, lookup: Lookup) -> Settings:
        desired = self.section.desired.copy()
        for ref in self.section.targets:
            desired[ref.field] = lookup(ref.resource, ref.name)
        return desired

    def prepare(self, current: Settings, desired: Settings) -> Settings:
        fields = merge_lists(current, desired, self.section.lists)
        if not self.section.replace_fields:
            return fields
        # Some partial endpoints replace selected subobjects as a whole.
        fields = deepcopy(fields)
        for path in self.section.replace_fields:
            declared, key = reference_parent(fields, path)
            if key not in declared:
                continue
            previous, _ = reference_parent(current, path)
            if key in previous:
                declared[key] = overlay(
                    mapping(previous[key], path), mapping(declared[key], path)
                )
        return fields

    def read(self) -> Settings:
        response = retry_read(
            lambda: self.client.request(
                self.section.read_method, self.section.path
            ).raise_for_status()
        )
        row = mapping(response.json(), self.section.name)
        if self.section.envelope:
            for key in self.section.envelope.split("."):
                row = mapping(row.get(key), self.section.name)
        self.section.write.settings_id(row, self.section.identifier_type)
        return row

    def write(self, settings: Settings) -> None:
        operation = self.section.write
        operation.send(
            self.client,
            settings,
            operation.settings_id(settings, self.section.identifier_type),
        )
        if self.section.restart and self.restart_marker:
            self.restart_marker.touch()


type Finalizers = dict[str, Callable[[httpx.Client], None]]


@dataclass
class PendingSettings:
    endpoint: SettingsResource
    catalog: Catalog
    changes: list[str]

    def apply(self) -> None:
        # Rebuild the whole section from fresh state once IDs are assigned.
        desired = self.endpoint.resolve(self.catalog.lookup)
        self.endpoint.plan(desired).apply()


type SectionPlan = SettingsPlan | PendingSettings


def plan_section(endpoint: SettingsResource, catalog: Catalog) -> SectionPlan:
    desired = endpoint.resolve(catalog.preview)
    plan = endpoint.plan(desired)
    if any(isinstance(value, PendingReference) for value in desired.values()):
        return PendingSettings(endpoint, catalog, plan.changes)
    return plan


@dataclass
class Reconciliation:
    settings: dict[str, SectionPlan]
    collections: list[Plan]
    finalizers: Finalizers
    deferred_settings: dict[str, Deferral] = field(default_factory=dict)

    def report(self) -> tuple[list[str], list[str]]:
        updated = [
            f"{name}.{field}"
            for name, plan in self.settings.items()
            for field in plan.changes
        ]
        updated.extend(self.finalizers)
        updated.extend(
            f"{name} ({wait.reason})" for name, wait in self.deferred_settings.items()
        )
        created: list[str] = []
        for collection in self.collections:
            model = collection.resource.model
            if model.private:
                updated.extend(
                    f"{model.name} (private, {wait.reason})"
                    for wait in dict.fromkeys(collection.deferred.values())
                )
                new = sum(change.identifier is None for change in collection.changes)
                changed = len(collection.changes) - new + len(collection.removals)
                if new:
                    created.append(f"{model.name} (private: {new})")
                if changed:
                    updated.append(f"{model.name} (private: {changed})")
                continue
            updated.extend(
                f"{model.name}.{key} ({wait.reason})"
                for key, wait in collection.deferred.items()
            )
            updated.extend(
                f"{model.name}.{key} (remove)" for key in collection.removals
            )
            for change in collection.changes:
                labels = created if change.identifier is None else updated
                labels.append(f"{model.name}.{change.key}")
        return updated, created

    def apply_settings(self, *, pending: bool) -> None:
        for name, plan in self.settings.items():
            if isinstance(plan, PendingSettings) != pending:
                continue
            try:
                plan.apply()
            except (ValueError, httpx.HTTPError) as error:
                raise ValueError(f"{name}: {error}") from error

    def apply(self, client: httpx.Client) -> None:
        self.apply_settings(pending=False)
        for collection in self.collections:
            collection.apply()
        self.apply_settings(pending=True)
        for finish in self.finalizers.values():
            finish(client)
        # Remove dependents before their targets, after other writes succeeded.
        for collection in reversed(self.collections):
            collection.remove()


type Handler = Callable[[httpx.Client, Collection, Credentials | None], HttpCollection]


@dataclass
class Service:
    handlers: ClassVar[dict[str, Handler]] = {}
    credentials: Credentials | None = None
    restart_marker: Path | None = None

    def configure_client(self, client: httpx.Client) -> None:
        """Configure service-specific HTTP hooks before any reads."""

    def collection(self, client: httpx.Client, model: Collection) -> HttpCollection:
        kind = model.spec.get("kind")
        if kind is None:
            return HttpCollection(client, model, self.credentials)
        handler = self.handlers.get(kind)
        if handler is None:
            raise ValueError(f"{model.name}: unsupported handler {kind}")
        return handler(client, model, self.credentials)

    def finalizers(self, _plans: list[Plan], /) -> Finalizers:
        return {}

    def plan(self, client: httpx.Client, declaration: Manifest) -> Reconciliation:
        resources = [
            self.collection(client, model)
            for model in declaration.collections
            if not model.spec.get("ordered")
        ]
        for resource in resources:
            resource.validate()
        catalog, collections = retry_read(lambda: plan_catalog(resources))
        settings: dict[str, SectionPlan] = {
            model.name: OrderedResource(client, model).plan()
            for model in declaration.collections
            if model.spec.get("ordered")
        }
        for section in declaration.sections:
            try:
                endpoint = SettingsResource(client, section, self.restart_marker)
                settings[section.name] = plan_section(endpoint, catalog)
            except (ValueError, httpx.HTTPError) as error:
                raise ValueError(f"{section.name}: {error}") from error
        return Reconciliation(settings, collections, self.finalizers(collections))

    def run(
        self, url: str, headers: dict[str, str], declaration: Manifest, *, preview: bool
    ) -> tuple[list[str], list[str]]:
        with connect(url, headers) as client:
            self.configure_client(client)
            plan = self.plan(client, declaration)
            if not preview:
                plan.apply(client)
                if self.credentials:
                    self.credentials.save()
            return plan.report()
