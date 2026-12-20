from dataclasses import dataclass
from functools import cached_property

import httpx

from ..collections import Identifier, Lookup
from ..manifest import Collection
from ..reconcile import Settings
from ..records import mapping
from .credentials import Credentials
from .formats import apply_scores, format_settings
from .profiles import profile_settings
from .providers import provider_settings, select_template


@dataclass
class ServarrCollection:
    client: httpx.Client
    model: Collection
    credentials: Credentials

    def read(self) -> object:
        response = self.client.get(self.model.path)
        response.raise_for_status()
        return response.json()

    def identifier(self, row: Settings) -> int:
        identifier = row.get("id")
        if type(identifier) is not int:
            raise ValueError(f"{self.model.name}: missing resource ID")
        return identifier

    def write(self, identifier: Identifier | None, body: Settings) -> None:
        path = self.model.path
        if identifier is None:
            response = self.client.post(path, json=body)
        else:
            response = self.client.put(f"{path}/{identifier}", json=body)
        response.raise_for_status()

    @cached_property
    def template(self) -> object:
        if not self.model.template:
            return None
        response = self.client.get(self.model.template)
        response.raise_for_status()
        return response.json()

    def new_row(self, key: str, desired: Settings) -> Settings:
        base: Settings = {}
        if self.model.kind == "provider":
            base = select_template(self.template, desired)
        elif self.model.kind == "profile":
            base = mapping(self.template, self.model.name).copy()
        base.pop("id", None)
        base[self.model.identity] = key
        return base

    def prepare(
        self,
        key: str,
        current: Settings | None,
        desired: Settings,
        lookup: Lookup,
        *,
        verify: bool,
    ) -> Settings:
        base = current if current is not None else self.new_row(key, desired)
        match self.model.kind:
            case "provider":
                label = f"{self.model.name}.{key}"
                fields = provider_settings(
                    label, base, desired, self.credentials, verify=verify
                )
            case "customformat":
                fields = format_settings(base, desired, self.template)
            case "profile":
                fields = profile_settings(base, desired)
                if "scores" in fields:
                    scores = mapping(fields.pop("scores"), "scores")
                    formats: Settings = {
                        name: lookup("customformat", name) for name in scores
                    }
                    fields["formatItems"] = apply_scores(base, scores, formats)
            case _:
                fields = desired
        return base | fields if current is None else fields
