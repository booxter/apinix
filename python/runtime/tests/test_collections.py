from dataclasses import dataclass
from typing import override

import httpx
import pytest

from apinix.client import MissingResourceError
from apinix.collections import (
    Catalog,
    CollectionResource,
    Deferral,
    Lookup,
    Plan,
    plan_catalog,
)
from apinix.engine import Reconciliation
from apinix.manifest import Collection, RestartRequiredError, load_collection
from apinix.reconcile import Settings, overlay


def plan_collections(resources: list[CollectionResource]) -> list[Plan]:
    _, plans = plan_catalog(resources)
    return plans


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
    identity: str | list[str] = "slug",
    **options: object,
) -> Directory:
    spec: Settings = {
        "identity": identity,
        "pattern": ".+",
        "path": f"/{name}",
        "create": True,
        "update": True,
        "settings": {"type": "object"},
        "remove": {"method": "DELETE", "path": f"/{name}/{{id}}"},
        **options,
    }
    return Directory(load_collection(name, spec, entries), {})


@pytest.mark.parametrize(
    ("options", "error"),
    [
        ({"identityOnly": True}, "identity-only"),
        ({"keyQuery": "name"}, "child read mode"),
        ({"parts": {"prefs": {"method": "POST", "path": "/prefs"}}}, "child and part"),
    ],
)
def test_reject_conflicting_child_bindings(options: Settings, error: str) -> None:
    child = {"method": "PUT", "path": "/prefs/{key}", "parentQuery": "user"}
    spec = {
        "identity": "name",
        "pattern": ".+",
        "path": "/users",
        "create": False,
        "update": True,
        "settings": {"type": "object"},
        "children": {"prefs": child},
    }
    with pytest.raises(ValueError, match=error):
        load_collection("users", spec | options, {"alice": {}})


def test_plan_keeps_selected_ids_through_apply_and_verification() -> None:
    choices = iter([42, 43])

    class Connections(Directory):
        @override
        def resolve_choices(
            self,
            _key: str,
            _current: Settings | None,
            desired: Settings,
            _catalog: Catalog,
            /,
        ) -> Settings:
            return desired | {"profileId": next(choices)}

    model = directory("servers", {"movies": {"profile": "HD"}}).model
    servers = Connections(model, {})
    for expected in (42, 43):
        plan = plan_collections([servers])[0]
        plan.apply()
        assert plan.current["movies"]["profileId"] == expected


def test_choices_use_planned_and_saved_settings() -> None:
    class Links(Directory):
        @override
        def resolve_choices(
            self,
            _key: str,
            _current: Settings | None,
            desired: Settings,
            catalog: Catalog,
            /,
        ) -> Settings:
            saved, planned = catalog.settings("servers", str(desired["server"]))
            return desired | {"url": (saved | planned)["url"]}

    servers = directory("servers", {"new": {"url": "one"}, "edited": {"url": "two"}})
    servers.records = {
        "a": {"uid": "a", "slug": "edited", "url": "old"},
        "b": {"uid": "b", "slug": "saved", "url": "three"},
    }
    entries: Settings = {key: {"server": key} for key in ("new", "edited", "saved")}
    refs = {"server": {"resource": "servers", "field": "serverId", "many": False}}
    links = Links(directory("links", entries, references=refs).model, {})
    plans = plan_collections([links, servers])
    assert not links.records
    for plan in plans:
        plan.apply()
    assert {row["serverId"]: row["url"] for row in links.records.values()} == {
        "uid-2": "one",
        "a": "two",
        "b": "three",
    }


def test_removal_requires_explicit_intent() -> None:
    people = directory("people", {"old": {"absent": True}})
    for key in ("old", "other"):
        people.records[key] = {"uid": key, "slug": key}
    plan = plan_collections([people])[0]
    assert set(people.records) == {"old", "other"}
    plan.remove()
    assert set(people.records) == {"other"}
    assert not plan_collections([people])[0].removals


@pytest.mark.parametrize("failure", ["create", "finalize"])
def test_retry_preserves_dependencies_until_finalizers_succeed(failure: str) -> None:
    events: list[str] = []

    class TrackedDirectory(Directory):
        @override
        def write(self, current: Settings | None, fields: Settings) -> None:
            if failure == "create" and self.model.name == "people":
                raise ValueError("creation failed")
            super().write(current, fields)

        @override
        def remove(self, row: Settings) -> None:
            events.append(self.model.name)
            super().remove(row)

    users = directory("people", {"old": {"absent": True}, "new": {}})
    groups = directory(
        "teams",
        {"ops": {"absent": True}, "docs": {"lead": "new"}},
        references={"lead": {"resource": "people", "field": "owner", "many": False}},
    )
    people = TrackedDirectory(users.model, {})
    teams = TrackedDirectory(groups.model, {})
    people.records["old"] = {"uid": "old", "slug": "old"}
    teams.records["ops"] = {"uid": "ops", "slug": "ops", "owner": "old"}

    def finish(_: httpx.Client) -> None:
        assert {row["slug"] for row in people.records.values()} == {"old", "new"}
        assert "ops" in teams.records
        if failure == "finalize":
            raise ValueError("finalizer failed")
        events.append("finalize")

    def reconcile(client: httpx.Client) -> None:
        plans = plan_collections([teams, people])
        Reconciliation({}, plans, {"finish": finish}).apply(client)

    with httpx.Client() as client:
        with pytest.raises(ValueError, match="failed"):
            reconcile(client)
        assert not events
        assert "old" in people.records
        assert "ops" in teams.records
        if failure == "create":
            assert set(teams.records) == {"ops"}

        failure = ""
        reconcile(client)
    assert events == ["finalize", "teams", "people"]
    assert len(teams.records) == len(people.records) == 1
    assert "ops" not in teams.records
    assert "old" not in people.records
    assert not any(plan.changes for plan in plan_collections([teams, people]))


def test_created_and_unmanaged_references() -> None:
    people = directory("people", {"amy": {}})
    people.records["external"] = {"slug": "sam", "uid": "external"}
    teams = directory(
        "teams",
        {"ops": {"lead": "amy", "members": ["sam", "amy"]}},
        references={
            "lead": {"resource": "people", "field": "owner", "many": False},
            "members": {"resource": "people", "field": "roster", "many": True},
        },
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
        references={"members": {"resource": "people", "field": "roster", "many": True}},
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
        optionalIdentity=["port"],
    )
    rules.records["one"] = {"site": "a", "port": 80, "uid": "one"}
    rules.records["all"] = {"site": "a", "port": None, "uid": "all"}
    plan_collections([rules])[0].apply()
    assert rules.records["all"]["active"] is True
    assert "active" not in rules.records["one"]
    assert not plan_collections([rules])[0].changes


def test_identity_preserves_order_unless_declared_unordered() -> None:
    for unordered in [[], ["ids"]]:
        items = directory(
            "items",
            {"local": {"ids": [1, 2]}},
            identity=["ids"],
            unorderedIdentity=unordered,
        )
        items.records["a"] = {"uid": "a", "ids": [2, 1]}
        plan = plan_collections([items])[0]
        assert bool(plan.changes) == (not unordered)

    with pytest.raises(ValueError, match="unordered identity"):
        directory("items", {}, identity=["ids"], unorderedIdentity=["other"])


def test_references_can_collide_with_ids_after_lookup() -> None:
    people = directory("people", {})
    people.records["1"] = {"uid": "1", "slug": "amy"}
    links = directory(
        "links",
        {"one": {"person": "amy"}, "two": {"owner": "1"}},
        identity=["owner"],
        references={"person": {"resource": "people", "field": "owner", "many": False}},
    )
    with pytest.raises(ValueError, match="duplicate identity"):
        plan_collections([links, people])
    assert not links.records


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
            "templatePath": "/templates",
            "fieldLayout": {
                "group": "rules",
                "name": "key",
                "value": "data",
                "member": "title",
                "selector": "kind",
                "fields": "parameters",
            },
            "fieldsByImplementation": {"Owner": {"value": {"reference": "people"}}},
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
        references={
            "policy.names": {"resource": "libraries", "field": "ids", "many": True}
        },
    )
    for plan in plan_collections([accounts, libraries]):
        plan.apply()
    assert accounts.records["uid-0"]["policy"] == {"ids": ["uid-0"]}
    assert not any(plan.changes for plan in plan_collections([accounts, libraries]))


def test_deferred_entry_does_not_hide_other_missing_entries() -> None:
    class PendingDirectory(Directory):
        @override
        def deferral(self, key: str, catalog: Catalog) -> Deferral | None:
            if key == "pending" and key not in catalog.rows["tasks"]:
                return Deferral("pending restart", restart=True)
            return None

    model = directory("tasks", {"pending": {}, "other": {}}, create=False).model
    tasks = PendingDirectory(model, {})
    with pytest.raises(MissingResourceError, match=r"tasks\.other"):
        plan_collections([tasks])

    tasks.records["1"] = {"uid": "1", "slug": "other"}
    plans = plan_collections([tasks])
    assert Reconciliation({}, plans, {}).report() == (
        ["tasks.pending (pending restart)"],
        [],
    )
    with pytest.raises(RestartRequiredError):
        plans[0].apply()

    tasks.records["2"] = {"uid": "2", "slug": "pending"}
    assert Reconciliation({}, plan_collections([tasks]), {}).report() == ([], [])


def test_external_dependency_allows_other_entries_to_converge() -> None:
    class ExternalDirectory(Directory):
        @override
        def deferral(self, key: str, catalog: Catalog) -> Deferral | None:
            if key == "external":
                return Deferral("waiting for login")
            return None

    model = directory("people", {"external": {}, "local": {}}).model
    people = ExternalDirectory(model, {})
    plan_collections([people])[0].apply()
    assert [row["slug"] for row in people.records.values()] == ["local"]
    assert Reconciliation({}, plan_collections([people]), {}).report() == (
        ["people.external (waiting for login)"],
        [],
    )


def test_top_level_implementation_references() -> None:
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
            "templatePath": "/templates",
            "fieldLayout": {
                "selector": "kind",
                "fields": "parameters",
                "name": "key",
                "value": "data",
            },
            "fieldsByImplementation": {"Owner": {"lead": {"reference": "people"}}},
        },
        {"ops": {"kind": "Owner", "parameters": {"lead": "sam"}}},
    )
    teams = Directory(model, {})
    for plan in plan_collections([teams, people]):
        plan.apply()
    assert teams.records["uid-0"]["parameters"] == {"lead": "uid-0"}
    assert not any(plan.changes for plan in plan_collections([teams, people]))
