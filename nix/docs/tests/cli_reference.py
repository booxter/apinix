"""Compare published CLI tables with the schema downloaded from each page."""

import json
import sys
from collections.abc import Iterator
from pathlib import Path

from lxml import html


def fields(model: dict, prefix: str = "") -> Iterator[str]:
    for name, child in model.get("properties", {}).items():
        path = prefix + name
        yield path
        yield from fields(child, path + ".")
    if "items" in model:
        yield from fields(model["items"], prefix + "*.")
    if isinstance(model.get("additionalProperties"), dict):
        yield from fields(model["additionalProperties"], prefix + "<name>.")
    for part in model.get("allOf", []):
        yield from fields(part, prefix)


def implementation_fields(model: dict) -> Iterator[tuple[str, set[str]]]:
    # Each rule covers the fields for one implementation.
    # Grouped implementations put the rules inside a map of specifications.
    for part in model.get("allOf", []):
        for selector in part.get("if", {}).get("properties", {}).values():
            if "const" in selector:
                paths = fields(part["then"])
                yield selector["const"], {path for path in paths if "." in path}
        yield from implementation_fields(part)
    for child in model.get("properties", {}).values():
        yield from implementation_fields(child)
    if isinstance(model.get("additionalProperties"), dict):
        yield from implementation_fields(model["additionalProperties"])


def table_fields(element: html.HtmlElement) -> set[str]:
    return {
        key.text_content().replace('"', "") for key in element.xpath(".//td[1]/code")
    }


def check_group(heading: html.HtmlElement, model: dict, location: str) -> None:
    documented = set()
    implementations = {}
    for element in heading.itersiblings():
        if element.tag in {"h2", "h3"}:
            break
        if element.tag == "table":
            documented.update(table_fields(element))
        elif element.tag == "details":
            implementations[element.findtext("summary")] = table_fields(element)

    missing = set(fields(model)) - documented
    assert not missing, (location, missing)
    for name, expected in implementation_fields(model):
        assert name in implementations, (location, name)
        assert expected == implementations[name], (
            location,
            name,
            expected ^ implementations[name],
        )


def check_page(directory: Path) -> None:
    schema = json.loads((directory / "schema.json").read_bytes())
    inventory = json.loads((directory / "fields.json").read_bytes())
    unquoted = {key.replace('"', "") for key in inventory}
    document = html.fromstring((directory / "index.html").read_bytes())
    for kind, groups in schema["properties"].items():
        if kind in ("resourceFiles", "settingsFiles"):
            group_kind = "resources" if kind == "resourceFiles" else "settings"
            for name in groups["properties"]:
                heading = document.get_element_by_id(f"{group_kind}-{name}")
                paths = heading.getnext().xpath("./code/text()")
                assert f"{kind}.{name}" in paths
            continue
        for name, group in groups["properties"].items():
            anchor = f"{kind}-{name}"
            heading = document.get_element_by_id(anchor)
            path = f"{kind}.{name}"
            model = group
            if "items" in group:
                model = group["items"]
                path += ".*"
            elif isinstance(group.get("additionalProperties"), dict):
                model = group["additionalProperties"]
                path += ".<name>"
            assert heading.getnext().findtext("code") == path, (directory, path)
            prefix = f"{kind}.{name}"
            expected = {f"{prefix}.{key}" for key in fields(model)}
            assert expected <= inventory.keys(), (
                directory,
                expected - inventory.keys(),
            )
            for selector, keys in implementation_fields(model):
                for key in keys:
                    path = f"{prefix} [{selector}].{key}"
                    assert path in unquoted, (directory, path)
            check_group(heading, model, f"{directory}#{anchor}")


if __name__ == "__main__":
    index, site = map(Path, sys.argv[1:])
    for path in json.loads(index.read_bytes()):
        check_page(site / path)
