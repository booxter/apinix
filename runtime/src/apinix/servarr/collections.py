from dataclasses import dataclass
from functools import cached_property

import httpx

from ..client import MissingResource
from ..collections import Lookup
from ..manifest import Collection
from ..reconcile import Settings, overlay
from ..records import mapping
from .client import read_collection
from .credentials import Credentials
from .profiles import prepare_profile
from .providers import provider_settings, select_template
from .specifications import specification_settings


@dataclass
class ServarrCollection:
    client: httpx.Client
    model: Collection
    credentials: Credentials

    def read(self) -> object:
        entries = read_collection(self.client, self.model.path)
        if self.model.name == "delayprofile" and not any(
            row.get("id") == 1 and row.get("tags") == [] for row in entries
        ):
            raise MissingResource("Missing built-in delay profile")
        return entries

    def identifier(self, row: Settings) -> int:
        identifier = row.get("id")
        if type(identifier) is not int:
            raise ValueError(f"{self.model.name}: missing resource ID")
        return identifier

    def write(self, current: Settings | None, fields: Settings) -> None:
        path = self.model.path
        if current is None:
            response = self.client.post(path, json=fields)
        else:
            response = self.client.put(
                f"{path}/{self.identifier(current)}", json=overlay(current, fields)
            )
        response.raise_for_status()

    @cached_property
    def template(self) -> object:
        if not self.model.template:
            return None
        response = self.client.get(self.model.template)
        response.raise_for_status()
        return response.json()

    def prepare(
        self,
        key: str,
        current: Settings | None,
        desired: Settings,
        lookup: Lookup,
        *,
        verify: bool,
    ) -> Settings:
        base = current if current is not None else {}
        # Order is applied after the server assigns IDs to new profiles.
        if self.model.name == "delayprofile":
            desired.pop("order", None)
        match self.model.kind:
            case "provider":
                if current is None:
                    base = select_template(
                        self.template, desired, indexer=self.model.name == "indexer"
                    )
                    base.pop("id", None)
                label = f"{self.model.name}.{key}"
                fields = provider_settings(
                    label, base, desired, self.credentials, verify=verify
                )
            case "specifications":
                fields = specification_settings(base, desired, self.template)
            case "profile":
                if current is None:
                    base = mapping(self.template, self.model.name).copy()
                    base.pop("id", None)
                fields = prepare_profile(base, desired, self.model.requires, lookup)
            case _:
                fields = desired
        if current is not None:
            return fields

        if isinstance(self.model.identity, str):
            base[self.model.identity] = key
        return base | fields
