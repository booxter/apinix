from typing import override

from apinix.collections import Lookup
from apinix.reconcile import Settings
from apinix.resources import HttpCollection

from .profiles import prepare_profile


class ServarrCollection(HttpCollection):
    @override
    def identifier(self, row: Settings) -> int:
        identifier = super().identifier(row)
        if type(identifier) is not int:
            raise ValueError(f"{self.model.name}: missing resource ID")
        return identifier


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
        base = self.new_row(key, desired) if current is None else current
        fields = prepare_profile(base, desired, self.model.requires, lookup)
        return fields if current is not None else base | fields
