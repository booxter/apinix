from dataclasses import dataclass

import httpx

from .collections import Identifier, Lookup
from .credentials import resolve_secrets
from .manifest import Collection, validate
from .operations import bindings
from .reconcile import Settings, overlay
from .records import mapping, merge_lists, rows


def read_collection(client: httpx.Client, path: str) -> list[Settings]:
    data = client.get(path).raise_for_status().json()
    if isinstance(data, list):
        return rows(data, path)

    # A partial list could turn an update into a duplicate creation.
    result: list[Settings] = []
    page = 1
    while True:
        payload = mapping(data, path)
        records = rows(payload.get("records"), path)
        total = payload.get("totalRecords")
        if payload.get("page") != page or not isinstance(total, int):
            raise ValueError(f"{path}: invalid pagination")
        result.extend(records)
        if len(result) == total:
            return result
        if not records or len(result) > total:
            raise ValueError(f"{path}: inconsistent page size")
        page += 1
        data = client.get(path, params={"page": page}).raise_for_status().json()


@dataclass
class HttpCollection:
    client: httpx.Client
    model: Collection

    def read(self) -> list[Settings]:
        model = self.model
        if model.paged:
            return read_collection(self.client, model.path)
        if model.key_query:
            result = []
            for key in model.entries:
                response = self.client.get(model.path, params={model.key_query: key})
                if response.status_code != 404:
                    result.append(mapping(response.raise_for_status().json(), key))
            return result

        data = self.client.get(model.path).raise_for_status().json()
        if model.envelope:
            data = mapping(data, model.name)[model.envelope]
        entries = rows(data, model.name)
        if model.identity_only:
            # Discard sensitive values returned alongside the names.
            identity = model.identity
            assert isinstance(identity, str)
            return [{identity: item[identity]} for item in entries]
        return entries

    def identifier(self, row: Settings) -> Identifier:
        value = row.get(self.model.identifier)
        if (
            type(value) is int
            or isinstance(value, str)
            and value not in ("", ".", "..")
        ):
            return value
        raise ValueError(f"{self.model.name}: missing resource ID")

    def prepare(
        self,
        key: str,
        current: Settings | None,
        desired: Settings,
        lookup: Lookup,
        *,
        verify: bool,
    ) -> Settings:
        return self.fields(key, current, desired)

    def fields(self, key: str, current: Settings | None, desired: Settings) -> Settings:
        model = self.model
        if current is None and "onCreate" in model.settings:
            validate(
                model.settings["onCreate"], desired, f"{model.name}.{key} creation"
            )
        properties = mapping(model.settings.get("properties", {}), model.name)
        fields: Settings = {}
        if current is None and isinstance(model.identity, str):
            fields[model.identity] = key
        for name, value in desired.items():
            spec = mapping(properties.get(name, {}), name)
            if current is not None and spec.get("createOnly"):
                continue
            wire = str(spec.get("wire", name))
            if (
                current is not None
                and spec.get("immutable")
                and current.get(wire) != value
            ):
                raise ValueError(f"{model.name}.{key}: cannot change {name}")
            if "lists" in spec:
                previous = mapping((current or {}).get(wire, {}), wire)
                value = merge_lists(
                    previous, mapping(value, name), bindings(spec["lists"])
                )
            fields[wire] = value
        return resolve_secrets(model.settings, fields)

    def write(self, current: Settings | None, fields: Settings) -> None:
        model = self.model
        operation = model.insert if current is None else model.write
        row = overlay(current or {}, fields)
        if operation:
            identifier = self.identifier(current) if current is not None else None
            response = operation.send(self.client, row, identifier)
            if not model.parts:
                return
            # New records can have defaults that must survive partial writes.
            current = mapping(response.json(), model.name)
            row = overlay(current, fields)
        if not model.parts or current is None:
            raise ValueError(f"{model.name}: missing write operation")
        for field, part in model.parts.items():
            if field in fields and row[field] != current.get(field):
                part.send(self.client, row, self.identifier(current))
        self.write_extra(current, fields)

    def write_extra(self, current: Settings, fields: Settings) -> None:
        """Apply service-specific child resources after the row has an ID."""
