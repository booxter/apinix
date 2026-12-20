from typing import override

from ..client import MissingResourceError
from ..collections import Lookup
from ..reconcile import Settings
from ..records import mapping
from ..resources import HttpCollection
from .profiles import prepare_profile


class ServarrCollection(HttpCollection):
    @override
    def identifier(self, row: Settings) -> int:
        identifier = super().identifier(row)
        if type(identifier) is not int:
            raise ValueError(f"{self.model.name}: missing resource ID")
        return identifier


class DelayProfiles(ServarrCollection):
    @override
    def read(self) -> list[Settings]:
        entries = super().read()
        if not any(row.get("id") == 1 and row.get("tags") == [] for row in entries):
            raise MissingResourceError("Missing built-in delay profile")
        return entries

    @override
    def fields(self, key: str, current: Settings | None, desired: Settings) -> Settings:
        # Apply order after the server assigns IDs to new profiles.
        desired.pop("order", None)
        return super().fields(key, current, desired)


class Profiles(ServarrCollection):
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
        base = current
        if base is None:
            base = mapping(self.template, self.model.name).copy()
            base.pop(self.model.identifier, None)
        fields = prepare_profile(base, desired, self.model.requires, lookup)
        if current is not None:
            return fields

        if isinstance(self.model.identity, str):
            base[self.model.identity] = key
        return base | fields
