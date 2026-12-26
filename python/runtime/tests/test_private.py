import json
from pathlib import Path

import pytest
from jsonschema import Draft7Validator

from apinix.credentials import resolve_secrets
from apinix.json_schema import declaration_schema
from apinix.manifest import load_collection, load_manifest

USERS = {
    "path": "/users",
    "identity": "name",
    "pattern": ".+",
    "settings": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "passwordFile": {
                "type": "string",
                "pattern": "^/",
                "secretFor": "Password",
            },
        },
    },
    "create": False,
    "update": False,
}


@pytest.mark.parametrize(
    ("files", "inline", "valid"),
    [
        ({"users": "/missing"}, {}, True),
        ({"users": {"path": "/missing"}}, {}, True),
        ({"users": {"path": "/missing", "format": "json"}}, {}, True),
        ({"users": {"format": "json"}}, {}, False),
        ({"users": {"path": "/missing", "format": "xml"}}, {}, False),
        ({"users": {"path": "relative"}}, {}, False),
        ({"users": "relative"}, {}, False),
        ({"unknown": "/missing"}, {}, False),
        ({"users": "/missing"}, {"users": {"alice": {}}}, False),
    ],
)
def test_offline_validation(
    tmp_path: Path, files: dict[str, object], inline: dict[str, object], *, valid: bool
) -> None:
    model: dict[str, object] = {"sections": {}, "resources": {"users": USERS}}
    schema = tmp_path / "model.json"
    schema.write_text(json.dumps(model))
    value = {"resourceFiles": files, "resources": inline}
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(value))
    assert Draft7Validator(declaration_schema(model)).is_valid(value) == valid
    if valid:
        assert load_manifest(schema, manifest, offline=True).skipped == ("users",)
    else:
        with pytest.raises(ValueError, match="resourceFiles"):
            load_manifest(schema, manifest, offline=True)


def test_private_settings(tmp_path: Path) -> None:
    schema = tmp_path / "model.json"
    fields = {
        "account": USERS["settings"],
        "user": {"type": "string"},
        "port": {"type": "integer", "minimum": 1},
        "enabled": {"type": "boolean"},
    }
    section = {
        "path": "/mail",
        "settings": {
            "type": "object",
            "properties": fields,
            "additionalProperties": False,
        },
        "write": {"method": "PUT", "path": "/mail"},
    }
    schema.write_text(json.dumps({"sections": {"mail": section}, "resources": {}}))
    manifest = tmp_path / "manifest.json"
    files = {key: str(tmp_path / key) for key in ("user", "port", "account")}
    manifest.write_text(
        json.dumps(
            {
                "settings": {"mail": {"enabled": True}},
                "settingsFiles": {"mail": files},
            }
        )
    )
    assert load_manifest(schema, manifest, offline=True).sections[0].desired == {
        "enabled": True
    }

    (tmp_path / "user").write_text("true\n")
    (tmp_path / "port").write_text("465")
    account = tmp_path / "account"
    account.write_text("password: private-value")
    assert load_manifest(schema, manifest).sections[0].desired == {
        "enabled": True,
        "user": "true",
        "port": 465,
        "account": {"Password": "private-value"},
    }
    account.write_text("passwordFile: /private-value")
    with pytest.raises(ValueError, match="Cannot load private settings"):
        load_manifest(schema, manifest)

    account.write_text("{}")
    (tmp_path / "port").write_text("0")
    with pytest.raises(ValueError, match="Cannot load private settings"):
        load_manifest(schema, manifest)


def test_format_is_independent_of_filename(tmp_path: Path) -> None:
    schema = tmp_path / "model.json"
    schema.write_text(json.dumps({"sections": {}, "resources": {"users": USERS}}))
    source = tmp_path / "users.json"
    source.write_text("alice: {}")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"resourceFiles": {"users": str(source)}}))
    assert load_manifest(schema, manifest).collections[0].entries == {"alice": {}}
    spec = {"path": str(source), "format": "json"}
    manifest.write_text(json.dumps({"resourceFiles": {"users": spec}}))
    with pytest.raises(ValueError, match="Cannot load private collection users"):
        load_manifest(schema, manifest)
    source.write_text('{"bob": {}}')
    assert load_manifest(schema, manifest).collections[0].entries == {"bob": {}}


def test_ordered_and_fixed_collections(tmp_path: Path) -> None:
    operation = {"method": "PUT", "path": "/order"}
    ordered = {
        **USERS,
        "identity": ["name"],
        "ordered": True,
        "create": True,
        "update": True,
        "insert": operation,
        "write": operation,
        "settings": {"type": "object"},
    }
    fixed = {
        **USERS,
        "fixedKeys": True,
        "settings": {"type": "object", "properties": {"one": {"type": "object"}}},
    }
    schema = tmp_path / "model.json"
    schema.write_text(
        json.dumps({"sections": {}, "resources": {"order": ordered, "fixed": fixed}})
    )
    order = tmp_path / "order.json"
    order.write_text('[{"name":"b"},{"name":"a"}]')
    choices = tmp_path / "fixed.yaml"
    choices.write_text("one: {}")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({"resourceFiles": {"order": str(order), "fixed": str(choices)}})
    )
    first, second = load_manifest(schema, manifest).collections
    assert list(first.entries.values()) == [{"name": "b"}, {"name": "a"}]
    assert second.entries == {"one": {}}


def test_embedded_password_preserves_wire_name() -> None:
    value = {"alice": {"password": "/literal"}}
    with pytest.raises(ValueError, match="additionalProperties"):
        load_collection("users", USERS, value)
    users = load_collection("users", USERS, value, private=True)
    assert resolve_secrets(users.entry_schema("alice"), users.entries["alice"]) == {
        "Password": "/literal"
    }


@pytest.mark.parametrize("entry", [{"passwordFile": "/run/key"}, {"password": ""}])
def test_private_password_requires_a_value(entry: dict[str, str]) -> None:
    with pytest.raises(ValueError, match="invalid setting"):
        load_collection("users", USERS, {"alice": entry}, private=True)


def test_private_implementation_fields() -> None:
    model = {
        **USERS,
        "settings": {"type": "object"},
        "templatePath": "/templates",
        "fieldLayout": {
            "selector": "kind",
            "fields": "options",
            "secrets": "files",
            "name": "key",
            "value": "value",
        },
        "fieldsByImplementation": {"Plugin": {"token": {"type": "secret"}}},
    }
    entry = {"kind": "Plugin", "options": {"token": "value"}}
    with pytest.raises(ValueError, match="invalid setting"):
        load_collection("plugins", model, {"example": entry})
    load_collection("plugins", model, {"example": entry}, private=True)
    for invalid in ({"files": {"token": "/run/key"}}, {"options": {"typo": 1}}):
        with pytest.raises(ValueError, match="invalid setting"):
            load_collection(
                "plugins", model, {"example": entry | invalid}, private=True
            )
