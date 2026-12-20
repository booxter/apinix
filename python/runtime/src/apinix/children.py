from collections.abc import Iterable, Iterator
from dataclasses import dataclass

import httpx

from apinix_core.contract import Child

from .operations import bind_path
from .reconcile import Settings, overlay
from .records import mapping


@dataclass(frozen=True)
class ChildRecord:
    path: str
    params: dict[str, str]
    desired: Settings
    group: str | None
    key: str

    def read(self, client: httpx.Client) -> Settings:
        result = client.get(self.path, params=self.params).raise_for_status()
        return mapping(result.json(), self.path)


def records(
    child: Child, desired: Settings, parent: int | str
) -> Iterator[ChildRecord]:
    groups: Iterable[tuple[str | None, object]] = (
        desired.items() if "groupQuery" in child else [(None, desired)]
    )
    for group, values in groups:
        params = {child["parentQuery"]: str(parent)}
        if group is not None:
            params[child["groupQuery"]] = group
        for key, entry in mapping(values, child["path"]).items():
            yield ChildRecord(
                bind_path(child["path"], key), params, mapping(entry, key), group, key
            )


def read_children(
    client: httpx.Client, child: Child, desired: Settings, parent: int | str
) -> Settings:
    result: Settings = {group: {} for group in desired} if "groupQuery" in child else {}
    for record in records(child, desired, parent):
        target = result
        if record.group is not None:
            target = mapping(result.setdefault(record.group, {}), record.group)
        target[record.key] = record.read(client)
    return result


def write_children(
    client: httpx.Client,
    child: Child,
    desired: Settings,
    parent: int | str,
    previous: Settings | None,
) -> None:
    for record in records(child, desired, parent):
        if previous is None:
            # Only a new parent lacks a snapshot. Its ID is now available.
            live = record.read(client)
        else:
            group = record.group
            source = previous if group is None else mapping(previous[group], group)
            live = mapping(source[record.key], record.key)
        updated = overlay(live, record.desired)
        if updated != live:
            client.request(
                child["method"], record.path, params=record.params, json=updated
            ).raise_for_status()
