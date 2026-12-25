from dataclasses import dataclass, replace
from typing import override

import pytest

from apinix.client import MissingResourceError
from apinix.collections import CollectionResource, Lookup, plan_collections
from apinix.manifest import Collection, load_collection
from apinix.reconcile import Settings, overlay
from apinix_core.model import Reference


@dataclass
class Directory(CollectionResource):
    model: Collection
    records: dict[str, Settings]

    @override
    def read(self) -> object:
        return list(self.records.values())

    @override
    def remove(self, row: Settings) -> None:
        del self.records[self.identifier(row)]

    @override
    def identifier(self, row: Settings) -> str:
        return str(row["uid"])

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
        if isinstance(self.model.spec["identity"], list):
            return desired
        return {"slug": key} | desired

    @override
    def write(self, current: Settings | None, fields: Settings) -> None:
        body = overlay(current or {}, fields)
        uid = (
            self.identifier(current)
            if current is not None
            else f"uid-{len(self.records)}"
        )
        self.records[uid] = body | {"uid": uid}


def directory(
    name: str,
    entries: Settings,
    *,
    identity: str | list[str] = "slug",
    unordered: tuple[str, ...] = (),
    optional: tuple[str, ...] = (),
    **references: Settings,
) -> Directory:
    model = load_collection(
        name,
        {
            "identity": identity,
            "unorderedIdentity": list(unordered),
            "optionalIdentity": list(optional),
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


def test_removal_requires_explicit_intent() -> None:
    people = directory("people", {"old": {"absent": True}})
    people.model = replace(
        people.model, remove={"method": "DELETE", "path": "/people/{id}"}
    )
    for key in ("old", "other"):
        people.records[key] = {"uid": key, "slug": key}
    plan = plan_collections([people])[0]
    assert set(people.records) == {"old", "other"}
    plan.remove()
    assert set(people.records) == {"other"}
    assert not plan_collections([people])[0].removals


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
    with pytest.raises(MissingResourceError, match="unknown"):
        plan_collections([teams, people])
    assert not people.records
    assert not teams.records


def test_match_multiple_fields_without_sending_the_local_key() -> None:
    link = directory(
        "links",
        {"local": {"site": "a", "port": 2, "active": True}},
        identity=["site", "port"],
    )
    link.records["other"] = {"uid": "other", "site": "a", "port": 1}
    for plan in plan_collections([link]):
        plan.apply()
    assert link.records["uid-1"] == {
        "uid": "uid-1",
        "site": "a",
        "port": 2,
        "active": True,
    }
    assert not plan_collections([link])[0].changes

    link.records["duplicate"] = link.records["uid-1"] | {"uid": "duplicate"}
    with pytest.raises(ValueError, match="ambiguous"):
        plan_collections([link])


def test_absent_condition_is_not_a_wildcard() -> None:
    rules = directory(
        "rules",
        {"all": {"site": "a", "active": True}},
        identity=["site", "port"],
        optional=("port",),
    )
    rules.records["one"] = {"site": "a", "port": 80, "uid": "one"}
    rules.records["all"] = {"site": "a", "port": None, "uid": "all"}
    plan_collections([rules])[0].apply()
    assert rules.records["all"]["active"] is True
    assert "active" not in rules.records["one"]
    assert not plan_collections([rules])[0].changes


def test_identity_preserves_order_unless_declared_unordered() -> None:
    for unordered in [(), ("ids",)]:
        items = directory(
            "items", {"local": {"ids": [1, 2]}}, identity=["ids"], unordered=unordered
        )
        items.records["a"] = {"uid": "a", "ids": [2, 1]}
        plan = plan_collections([items])[0]
        assert bool(plan.changes) == (not unordered)

    with pytest.raises(ValueError, match="unordered identity"):
        directory("items", {}, identity=["ids"], unordered=("other",))


def test_incomplete_or_duplicate_identity_fails_before_writes() -> None:
    for entries in (
        {"one": {"port": 2}},
        {"one": {"site": "a", "port": 2}, "two": {"site": "a", "port": 2}},
    ):
        link = directory("links", dict(entries), identity=["site", "port"])
        with pytest.raises(ValueError, match="identity"):
            plan_collections([link])
        assert not link.records


def test_nested_references_follow_new_and_existing_entries() -> None:
    people = directory("people", {"amy": {}})
    people.records["external"] = {"slug": "sam", "uid": "external"}
    rules = {
        key: {"kind": "Owner", "parameters": {"value": value}}
        for key, value in [("primary.name", "amy"), ("backup", "sam"), ("numeric", 4)]
    }
    model = load_collection(
        "teams",
        {
            "identity": "slug",
            "pattern": ".+",
            "path": "/teams",
            "settings": {"type": "object"},
            "create": True,
            "update": False,
            "variant": {
                "group": "rules",
                "name": "key",
                "value": "data",
                "member": "title",
                "discriminator": "kind",
                "fields": "parameters",
            },
            "implementations": {"Owner": {"value": {"reference": "people"}}},
        },
        {"ops": {"rules": rules}},
    )
    teams = Directory(model, {})
    plans = plan_collections([teams, people])
    assert teams.records == {}
    for plan in plans:
        plan.apply()
    actual = teams.records["uid-0"]["rules"]
    assert isinstance(actual, dict)
    assert actual["primary.name"]["parameters"]["value"] == "uid-1"
    assert actual["backup"]["parameters"]["value"] == "external"
    assert actual["numeric"]["parameters"]["value"] == 4
    assert not any(plan.changes for plan in plan_collections([teams, people]))


def test_nested_reference_to_new_resource() -> None:
    libraries = directory("libraries", {"Movies": {}})
    accounts = directory(
        "accounts",
        {"alice": {"policy": {"names": ["Movies"]}}},
    )
    accounts.model.references["policy.names"] = Reference(
        resource="libraries", field="ids", many=True
    )
    for plan in plan_collections([accounts, libraries]):
        plan.apply()
    assert accounts.records["uid-0"]["policy"] == {"ids": ["uid-0"]}
    assert not any(plan.changes for plan in plan_collections([accounts, libraries]))


def test_top_level_variant_references() -> None:
    people = directory("people", {"sam": {}})
    model = load_collection(
        "teams",
        {
            "identity": "slug",
            "pattern": ".+",
            "path": "/teams",
            "settings": {"type": "object"},
            "create": True,
            "update": False,
            "variant": {
                "discriminator": "kind",
                "fields": "parameters",
                "name": "key",
                "value": "data",
            },
            "implementations": {"Owner": {"lead": {"reference": "people"}}},
        },
        {"ops": {"kind": "Owner", "parameters": {"lead": "sam"}}},
    )
    teams = Directory(model, {})
    for plan in plan_collections([teams, people]):
        plan.apply()
    assert teams.records["uid-0"]["parameters"] == {"lead": "uid-0"}
    assert not any(plan.changes for plan in plan_collections([teams, people]))
