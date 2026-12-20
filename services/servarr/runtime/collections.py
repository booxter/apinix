from ..client import MissingResource
from ..collections import Lookup
from ..reconcile import Settings
from ..records import mapping
from ..resources import HttpCollection
from .profiles import prepare_profile
from .specifications import specification_settings


class ServarrCollection(HttpCollection):
    def read(self) -> list[Settings]:
        entries = super().read()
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
            case "specifications":
                fields = specification_settings(base, desired, self.template)
            case "profile":
                if current is None:
                    base = mapping(self.template, self.model.name).copy()
                    base.pop("id", None)
                fields = prepare_profile(base, desired, self.model.requires, lookup)
            case _:
                return super().prepare(key, current, desired, lookup, verify=verify)
        if current is not None:
            return fields

        if isinstance(self.model.identity, str):
            base[self.model.identity] = key
        return base | fields
