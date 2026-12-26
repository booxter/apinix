"""Describe the value of each field by implementation and field name."""

import json
from pathlib import Path

from pydantic import TypeAdapter

from apinix_schema.components import Schema, mapping
from apinix_schema.documents import original
from apinix_schema.enrich import child
from apinix_servarr.shared import LANGUAGE_LISTS, VARIANTS

from .collections import COLLECTIONS
from .templates import describe_templates


def template_base(api: Schema, item: Schema, records: list[Schema]) -> Schema:
    """Relax only constraints contradicted by the captured GET response."""
    ref = item.get("$ref")
    if not isinstance(ref, str):
        return item
    base = child(api, "components", "schemas", ref.split("/")[-1])
    fields = child(base, "properties")
    required = TypeAdapter(list[str]).validate_python(base.get("required", []))
    common = [key for key in required if all(key in row for row in records)]
    extra = {key for row in records for key in row if key not in fields}
    if not extra and required == common:
        return item

    # A shared resource component can also describe writes. Keep it intact.
    model = base.copy()
    model["properties"] = fields | {key: {} for key in sorted(extra)}
    model.pop("required", None)
    if common:
        model["required"] = common
    return model


def provider_response(api: Schema, operation: Schema, data: object) -> None:
    # Some controllers omit the response body entirely.
    response = child(operation, "responses", "200")
    content = mapping(response.setdefault("content", {}))
    media = mapping(content.setdefault("application/json", {}))
    array = mapping(media.setdefault("schema", {"type": "array"}))
    if array.get("type") != "array":
        raise ValueError("Expected a template array")
    items = describe_templates(data)
    if "items" in array:
        records = TypeAdapter(list[Schema]).validate_python(data, strict=True)
        items["allOf"] = [template_base(api, child(array, "items"), records)]
    array["items"] = items


def response_example(operation: Schema, path: str, data: object) -> None:
    media = child(operation, "responses", "200", "content", "application/json")
    if "example" in media or "examples" in media:
        raise ValueError(f"Conflicting response example: {path}")
    media["example"] = data


def annotate(api: Schema, templates: Schema) -> None:
    for path, data in templates.items():
        operation = child(api, "paths", path, "get")
        policy = COLLECTIONS[path.split("/")[-2]]
        if policy.defaults_only:
            continue
        operation["x-apinix-source"] = path
        if policy.kind in VARIANTS:
            provider_response(api, operation, data)
        elif policy.kind in {"profile", "delay"}:
            response_example(operation, path, data)
        else:
            raise ValueError(f"Unclassified template: {path}")


def settings_choices(api: Schema, source: Path) -> None:
    choices = TypeAdapter(dict[str, dict[str, int]]).validate_json(
        (source / "choices.json").read_bytes(), strict=True
    )
    schemas = child(api, "components", "schemas")
    # Sonarr v5 renamed its config resources to settings resources.
    suffix = "SettingsResource" if "UiSettingsResource" in schemas else "ConfigResource"

    def bind(section: str, field: str, enum: str) -> None:
        option = child(schemas, section + suffix, "properties", field)
        if option.get("type") != "integer" or "enum" in option:
            raise ValueError(f"Expected an integer setting for {section}.{field}")
        option["x-apinix-named-ids"] = choices[enum]

    bind("Ui", "firstDayOfWeek", "DayOfWeek")
    if "ColonReplacementFormat" in choices:
        bind("Naming", "colonReplacementFormat", "ColonReplacementFormat")
    if "MultiEpisodeStyle" in choices:
        bind("Naming", "multiEpisodeStyle", "MultiEpisodeStyle")


def discover(source: Path) -> Schema:
    api = original(source)
    # StaticResource's catch-all parameter cannot be bound on the literal root.
    root = child(api, "paths", "/", "get")
    if root.get("tags") == ["StaticResource"] and "parameters" in root:
        root["parameters"] = [
            parameter
            for parameter in TypeAdapter(list[Schema]).validate_python(
                root["parameters"]
            )
            if (parameter.get("in"), parameter.get("name")) != ("path", "path")
        ]
    annotate(api, mapping(json.loads((source / "templates.json").read_bytes())))
    settings_choices(api, source)
    for route, filename in LANGUAGE_LISTS.items():
        path = f"/api/{source.name}/{route}"
        if not (source / filename).exists():
            continue
        operation = child(api, "paths", path, "get")
        response_example(operation, path, json.loads((source / filename).read_bytes()))
        operation["x-apinix-source"] = path

    info = child(api, "info")
    info["title"] = f"{info['title']} (discovered)"
    info["description"] = (
        "GET schema operations describe fields by implementation and name. "
        "Profile examples show available choices and delay protocols. "
        "Selector cardinality may be unknown.\n\n" + str(info.get("description", ""))
    )
    return api
