from dataclasses import dataclass
from typing import override

import httpx

from apinix.client import MissingResourceError, retry_read
from apinix.collections import Plan
from apinix.engine import Finalizers
from apinix.reconcile import Settings
from apinix.resources import read_collection

from .collections import ServarrCollection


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


def ranked_profiles(entries: dict[str, Settings]) -> list[str]:
    ranked: dict[int, str] = {}
    for key, entry in entries.items():
        if "order" not in entry:
            continue
        if not (entry.get("tags") or entry.get("tagNames")):
            raise ValueError(f"delayprofile.{key}: the default profile must stay last")
        rank = entry["order"]
        if type(rank) is not int or rank < 1 or rank in ranked:
            raise ValueError("Delay profile order must use unique positive integers")
        ranked[rank] = key
    if sorted(ranked) != list(range(1, len(ranked) + 1)):
        raise ValueError("Delay profile order must start at 1 without gaps")
    return [ranked[rank] for rank in sorted(ranked)]


@dataclass
class DelayOrder:
    plan: Plan
    keys: list[str]

    def changed(self) -> bool:
        current = self.plan.current
        return any(
            current.get(key, {}).get("order") != rank
            for rank, key in enumerate(self.keys, 1)
        )

    def apply(self, client: httpx.Client) -> None:
        # Creation appends new profiles and can already satisfy the order.
        if not self.changed():
            return
        path = self.plan.resource.model.path
        current = self.plan.current
        ids = [self.plan.resource.identifier(current[key]) for key in self.keys]
        # Omitting the predecessor moves a profile to the front on every
        # supported version. Unranked profiles retain their relative order.
        for identifier in reversed(ids):
            client.put(f"{path}/reorder/{identifier}").raise_for_status()

        rows = retry_read(lambda: read_collection(client, path))
        actual = {row["id"]: row["order"] for row in rows}
        if any(
            actual.get(identifier) != rank for rank, identifier in enumerate(ids, 1)
        ):
            raise ValueError("Delay profile order differs after update")


def plan_order(plans: list[Plan]) -> Finalizers:
    result: Finalizers = {}
    for plan in plans:
        if isinstance(plan.resource, DelayProfiles):
            model = plan.resource.model
            order = DelayOrder(plan, ranked_profiles(model.entries))
            if order.changed():
                result[f"{model.name}.order"] = order.apply
    return result
