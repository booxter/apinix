import pytest

from apinix.credentials import resolve_secrets
from apinix.manifest import load_collection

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
