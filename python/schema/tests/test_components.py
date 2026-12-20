import pytest

from apinix_schema.components import Components, Schema


def test_project_reachable_definitions() -> None:
    schemas: Schema = {}
    definitions: Schema = {
        "Tree": {
            "type": "object",
            "required": ["children"],
            "additionalProperties": False,
            "properties": {
                "children": {"type": "array", "items": {"$ref": "#/definitions/Tree"}},
                "kind": {"$ref": "#/definitions/Kind"},
            },
        },
        "Kind": {"type": "string", "enum": ["oak", "pine"]},
        "Private": {"type": "object"},
    }
    source = {"kind": "typescript", "file": "trees.ts"}
    root = Components(definitions, schemas, source).reference("Tree")
    assert set(schemas) == {"DiscoveredTree", "DiscoveredKind"}
    assert schemas["DiscoveredTree"] == {
        "type": "object",
        "x-apinix-source": {"kind": "typescript", "file": "trees.ts", "symbol": "Tree"},
        "properties": {
            "children": {"type": "array", "items": root},
            "kind": {"$ref": "#/components/schemas/DiscoveredKind"},
        },
    }


def test_protect_upstream_components() -> None:
    models = Components({}, {"DiscoveredItem": {}}, {"file": "items.ts"})
    with pytest.raises(ValueError, match="Conflicting"):
        models.reference("Item")
    with pytest.raises(ValueError, match="local"):
        models.project({"$ref": "https://example.org/items.json"})
    with pytest.raises(ValueError, match="Unsupported"):
        models.project({"oneOf": []})
