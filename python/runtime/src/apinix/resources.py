from dataclasses import dataclass
from functools import cached_property
from typing import ClassVar, override

import httpx

from apinix_core.contract import Pagination
from apinix_core.validation import check_capabilities

from .children import read_children, write_children
from .collections import CollectionResource, Identifier, Lookup
from .credentials import resolve_secrets
from .manifest import Collection, validate
from .masked import Credentials, MaskedFields
from .operations import Write, bind_path, bindings, checked_identifier
from .reconcile import Settings, overlay
from .records import mapping, merge_lists, rows
from .templates import CheckField, Narrow, merge_fields, merge_group, select_template


def read_collection(
    client: httpx.Client,
    path: str,
    envelope: str | None = None,
    pagination: Pagination | None = None,
) -> list[Settings]:
    data = client.get(path).raise_for_status().json()
    if not envelope:
        return rows(data, path)
    if not pagination:
        for key in envelope.split("."):
            data = mapping(data, path).get(key)
        return rows(data, path)

    return paged_rows(client, path, envelope, pagination, mapping(data, path))


def paged_rows(
    client: httpx.Client,
    path: str,
    envelope: str,
    pagination: Pagination,
    payload: Settings,
) -> list[Settings]:
    # A partial list could turn an update into a duplicate creation.
    expected = None
    result: list[Settings] = []
    page = 1
    while True:
        metadata = (
            mapping(payload.get(pagination["metadata"]), path)
            if "metadata" in pagination
            else payload
        )
        records = rows(payload.get(envelope), path)
        total = metadata.get(pagination["total"])
        if metadata.get(pagination["page"]) != page or type(total) is not int:
            raise ValueError(f"{path}: invalid pagination")
        if expected is not None and expected != total:
            raise ValueError(f"{path}: total changed during pagination")
        expected = total
        result.extend(records)
        if len(result) == total:
            return result
        if not records or len(result) > total:
            raise ValueError(f"{path}: inconsistent page size")
        page += 1
        cursor = len(result) if pagination.get("offset") else page
        response = client.get(
            path, params={pagination["query"]: cursor}
        ).raise_for_status()
        payload = mapping(response.json(), path)


@dataclass
class HttpCollection(CollectionResource):
    # The same kind can use ordinary writes in one family and commands in another.
    custom_writes: ClassVar[bool] = False

    client: httpx.Client
    model: Collection
    credentials: Credentials | None = None
    narrow: Narrow | None = None
    check_field: CheckField | None = None

    def __post_init__(self) -> None:
        spec = self.model.spec
        self.id_field = str(spec.get("identifier", spec["identity"]))
        self.insert = Write(spec["insert"]) if "insert" in spec else None
        self.update = Write(spec["write"]) if "write" in spec else None
        self.parts = {key: Write(part) for key, part in spec.get("parts", {}).items()}
        self.readable_parts = frozenset(spec.get("readParts", []))
        self.children = spec.get("children", {})

    def validate(self) -> None:
        model = self.model
        spec = model.spec
        check_capabilities(model.name, spec, custom=self.custom_writes)
        layout = spec.get("fieldLayout")
        if self.check_field and not layout:
            raise ValueError(f"{model.name}: missing fieldLayout")
        if layout and "secrets" in layout and not self.credentials:
            raise ValueError(f"{model.name}: no credential store for secret fields")

    @cached_property
    def template(self) -> object:
        path = self.model.spec.get("templatePath")
        if not path:
            raise ValueError(f"{self.model.name}: missing template route")
        return self.client.get(path).raise_for_status().json()

    @override
    def read(self) -> list[Settings]:
        model = self.model
        spec = model.spec
        if query := spec.get("keyQuery"):
            result = []
            for key in model.entries:
                response = self.client.get(spec["path"], params={query: key})
                if response.status_code != httpx.codes.NOT_FOUND:
                    result.append(mapping(response.raise_for_status().json(), key))
            return result

        entries = read_collection(
            self.client, spec["path"], spec.get("envelope"), spec.get("pagination")
        )
        if self.children or spec.get("identityOnly") or self.readable_parts:
            identity = spec["identity"]
            if not isinstance(identity, str):
                raise TypeError(f"{model.name}: expected a single identity field")
            if spec.get("identityOnly"):
                # Discard sensitive values returned alongside the names.
                return [{identity: item[identity]} for item in entries]
            for row in entries:
                declared = model.entries.get(str(row[identity]), {})
                self.read_parts(row, declared)
                for field, child in self.children.items():
                    if field in declared:
                        row[field] = read_children(
                            self.client,
                            child,
                            mapping(declared[field], field),
                            self.identifier(row),
                        )
        return entries

    def read_parts(self, row: Settings, desired: Settings) -> None:
        for field in sorted(self.readable_parts.intersection(desired)):
            path = bind_path(self.parts[field].spec["path"], self.identifier(row))
            row[field] = mapping(self.client.get(path).raise_for_status().json(), path)

    @override
    def identifier(self, row: Settings) -> Identifier:
        return checked_identifier(
            row.get(self.id_field),
            self.model.spec.get("identifierType"),
            self.model.name,
        )

    def new_row(self, key: str, desired: Settings) -> Settings:
        layout = self.model.spec.get("fieldLayout")
        if layout:
            base = select_template(layout, self.template, desired, self.narrow)
        else:
            base = mapping(self.template, self.model.name).copy()
        base.pop(self.id_field, None)
        identity = self.model.spec["identity"]
        if isinstance(identity, str):
            base[identity] = key
        return base

    @override
    def prepare(
        self,
        key: str,
        current: Settings | None,
        desired: Settings,
        lookup: Lookup,
        *,
        verify: bool,
    ) -> Settings:
        if "fieldLayout" not in self.model.spec:
            return self.fields(key, current, desired)
        return self.prepare_fields(key, current, desired, verify=verify)

    def prepare_fields(
        self, key: str, current: Settings | None, desired: Settings, *, verify: bool
    ) -> Settings:
        layout = self.model.spec["fieldLayout"]
        if "group" in layout:
            grouped = merge_group(
                layout, current or {}, desired, self.template, self.check_field
            )
            return self.fields(key, current, grouped)

        base = self.new_row(key, desired) if current is None else current
        masked = None
        if self.credentials and "secrets" in layout:
            implementation = str(base.get(layout["selector"]))
            definitions = self.model.spec["fieldsByImplementation"].get(
                implementation, {}
            )
            masked = MaskedFields(
                credentials=self.credentials,
                label=f"{self.model.name}.{key}",
                identifier=base.get(self.id_field),
                verify=verify,
                private=self.model.private,
                secret_fields=frozenset(
                    name
                    for name, field in definitions.items()
                    if field.get("type") == "secret"
                ),
            )

        fields = merge_fields(layout, base, desired, self.check_field, masked=masked)
        return fields if current is not None else base | fields

    def fields(self, key: str, current: Settings | None, desired: Settings) -> Settings:
        model = self.model
        schema = model.entry_schema(key)
        if current is None and "onCreate" in schema:
            validate(schema["onCreate"], desired, f"{model.name}.{key} creation")
        properties = mapping(schema.get("properties", {}), model.name)
        fields: Settings = {}
        identity = model.spec["identity"]
        if current is None and isinstance(identity, str):
            fields[identity] = key
        for name, declared in desired.items():
            spec = mapping(properties.get(name, {}), name)
            if current is not None and spec.get("createOnly"):
                continue
            wire = str(spec.get("wire", name))
            if (
                current is not None
                and spec.get("immutable")
                and current.get(wire) != declared
            ):
                raise ValueError(f"{model.name}.{key}: cannot change {name}")
            if "lists" in spec:
                previous = mapping((current or {}).get(wire, {}), wire)
                fields[wire] = merge_lists(
                    previous, mapping(declared, name), bindings(spec["lists"])
                )
            else:
                fields[wire] = declared
        return resolve_secrets(schema, fields)

    @override
    def remove(self, row: Settings) -> None:
        operation = self.model.spec.get("remove")
        if not operation:
            raise ValueError(f"{self.model.name}: removal unsupported")
        path = bind_path(operation["path"], self.identifier(row))
        self.client.request(operation["method"], path).raise_for_status()

    def finish_insert(self, row: Settings, response: httpx.Response) -> None:
        """Apply update-only fields without resending initial credentials."""
        model = self.model
        if not (self.insert and model.spec.get("partial") and self.update):
            return
        pending = {
            key: row[key] for key in self.insert.spec.get("omit", []) if key in row
        }
        if pending:
            created = mapping(response.json(), model.name)
            self.update.send(self.client, pending, self.identifier(created))

    def create_row(self, fields: Settings) -> httpx.Response:
        if not self.insert:
            raise ValueError(f"{self.model.name}: missing creation operation")
        response = self.insert.send(self.client, fields)
        self.finish_insert(fields, response)
        return response

    def update_body(self, current: Settings, fields: Settings) -> Settings | None:
        row = overlay(current, fields)
        if not any(row[key] != current.get(key) for key in fields):
            return None
        if self.model.spec.get("partial"):
            return {key: row[key] for key in fields}
        # Full updates preserve unmanaged values but exclude child snapshots.
        for key in self.children:
            row.pop(key, None)
        return row

    def write_parts(self, current: Settings, fields: Settings) -> None:
        row = overlay(current, fields)
        for field, part in self.parts.items():
            if field in fields and row[field] != current.get(field):
                part.send(self.client, row, self.identifier(current))

    @override
    def write(self, current: Settings | None, fields: Settings) -> None:
        parent = fields.copy()
        children = {}
        for key in self.children:
            if key in parent:
                children[key] = mapping(parent.pop(key), key)

        created = current is None
        if current is None:
            response = self.create_row(parent)
            # Only follow-up writes need a row and its server-assigned ID.
            if not self.parts and not children:
                return
            current = mapping(response.json(), self.model.name)
            self.read_parts(current, parent)
        elif self.update:
            body = self.update_body(current, parent)
            if body is not None:
                self.update.send(self.client, body, self.identifier(current))
        elif not self.parts and not children:
            raise ValueError(f"{self.model.name}: missing write operation")

        if self.parts:
            self.write_parts(current, parent)

        for name, desired in children.items():
            previous = None if created else mapping(current[name], name)
            write_children(
                self.client,
                self.children[name],
                desired,
                self.identifier(current),
                previous,
            )
