from typing import override

from apinix.collections import Lookup
from apinix.reconcile import Settings
from apinix.resources import HttpCollection

from .profiles import prepare_profile


class Profiles(HttpCollection):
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
        fields = prepare_profile(
            base, desired, self.model.spec.get("requires", {}), lookup
        )
        return fields if current is not None else base | fields
