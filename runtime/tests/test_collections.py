from dataclasses import dataclass

import pytest

from apinix.client import MissingResource
from apinix.collections import Identifier, Lookup, plan_collections
from apinix.manifest import Collection, load_collection
from apinix.reconcile import Settings


@dataclass
class Directory:
    model: Collection
    records: dict[str, Settings]

    def read(self) -> object:
        return list(self.records.values())

    def identifier(self, row: Settings) -> str:
        return str(row["uid"])

    def prepare(
        self,
        key: str,
        current: Settings | None,
        desired: Settings,
        lookup: Lookup,
        *,
        verify: bool,
    ) -> Settings:
        return {"slug": key} | desired

    def write(self, identifier: Identifier | None, body: Settings) -> None:
        uid = str(identifier) if identifier is not None else f"uid-{len(self.records)}"
        self.records[uid] = body | {"uid": uid}


def directory(name: str, entries: Settings, **references: Settings) -> Directory:
    model = load_collection(
        name,
        {
            "identity": "slug",
            "pattern": ".+",
            "path": f"/{name}",
            "create": True,
            "update": True,
            "settings": {"type": "object"},
            "references": references,
        },
        entries,
    )
    return Directory(model, {})


def test_created_and_unmanaged_references() -> None:
    people = directory("people", {"amy": {}})
    people.records["external"] = {"slug": "sam", "uid": "external"}
    teams = directory(
        "teams",
        {"ops": {"lead": "amy", "members": ["sam", "amy"]}},
        lead={"resource": "people", "field": "owner", "many": False},
        members={"resource": "people", "field": "roster", "many": True},
    )
    original: Settings = {"slug": "ops", "uid": "ops-1", "color": "red"}
    teams.records["ops-1"] = original.copy()

    plans = plan_collections([teams, people])
    assert teams.records["ops-1"] == original
    assert set(people.records) == {"external"}

    for plan in plans:
        plan.apply()
    assert teams.records["ops-1"] == original | {
        "owner": "uid-1",
        "roster": ["external", "uid-1"],
    }
    assert not any(plan.changes for plan in plan_collections([teams, people]))


def test_unknown_reference_blocks_the_whole_plan() -> None:
    people = directory("people", {"amy": {}})
    teams = directory(
        "teams",
        {"ops": {"members": ["amy", "unknown"]}},
        members={"resource": "people", "field": "roster", "many": True},
    )
    with pytest.raises(MissingResource, match="unknown"):
        plan_collections([teams, people])
    assert not people.records
    assert not teams.records
