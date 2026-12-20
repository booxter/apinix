from collections.abc import Iterator
from dataclasses import dataclass

import httpx

from .contract import Child
from .operations import api_path, bind_path
from .reconcile import Settings, overlay
from .records import mapping


def load_child(value: object) -> Child:
    spec = mapping(value, "child")
    parent = spec.get("parentQuery")
    if not isinstance(parent, str) or spec.get("method") not in ("POST", "PUT"):
        raise ValueError("Expected a child method and parent parameter")
    child: Child = {
        "path": api_path(spec, "child"),
        "method": "PUT" if spec["method"] == "PUT" else "POST",
        "parentQuery": parent,
    }
    if "groupQuery" in spec:
        group = spec["groupQuery"]
        if not isinstance(group, str) or group == parent:
            raise ValueError("Invalid child group parameter")
        child["groupQuery"] = group
    return child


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
    groups: dict[str | None, object] = {None: desired}
    if "groupQuery" in child:
        groups = {name: value for name, value in desired.items()}
    for group, values in groups.items():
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
