import re
from graphlib import TopologicalSorter

from openapi_pydantic.v3.v3_0 import OpenAPI, Operation, PathItem

from apinix_core import validation
from apinix_core.contract import Child, Write
from apinix_core.model import Collection, Section

from .fields import properties
from .openapi import (
    parameters,
    request_schema,
    resolve,
    wrapped_schema,
    write_operation,
)


def check_coverage(label: str, candidates: set[str], *classified: set[str]) -> None:
    unknown = candidates.difference(*classified)
    if unknown:
        raise ValueError(f"Unclassified {label}: {', '.join(sorted(unknown))}")


def route_for(api: OpenAPI, path: str) -> tuple[str, PathItem]:
    if path in api.paths:
        return path, api.paths[path]
    # Some configuration stores expose one named endpoint per registered key.
    parent, _, key = path.rpartition("/")
    if key and "{" not in key:
        for template, route in api.paths.items():
            base, _, field = template.rpartition("/")
            if base == parent and field.startswith("{") and field.endswith("}"):
                return template, route
    raise ValueError(f"Missing route: {path}")


def check_parameters(
    api: OpenAPI,
    path: str,
    operation: Operation,
    bound: set[str],
    *,
    identifier: bool = False,
) -> None:
    params = parameters(api, api.paths[path], operation)
    slots = re.findall(r"\{(\w+)\}", path)
    declared = {name for location, name in params if location == "path"}
    if len(slots) > int(identifier) or set(slots) != declared:
        raise ValueError(f"{path}: invalid path bindings")
    query = [p for p in params.values() if p.param_in == "query"]
    if unknown := bound - {p.name for p in query}:
        raise ValueError(f"{path}: unknown parameters {sorted(unknown)}")
    if missing := {p.name for p in query if p.required} - bound:
        raise ValueError(f"{path}: missing parameters {sorted(missing)}")


def wire_fields(section: Section) -> set[str]:
    return {
        str(field.get("secretFor", field.get("wire", name)))
        for name, field in properties(section["settings"]).items()
    }


def check_write(
    api: OpenAPI, write: Write, fields: set[str], *, identifier: bool = True
) -> None:
    path = write["path"]
    template, route = route_for(api, path)
    operation = write_operation(route, write)
    bound = set(write.get("query", {})) | set(write.get("constants", {}))
    check_parameters(
        api, template, operation, bound, identifier=identifier or template != path
    )

    project = write.get("project", {})
    sources = set(project.values()) | set(write.get("query", {}).values())
    if "body" in write:
        sources.add(write["body"])
    if missing := sources - fields:
        raise ValueError(f"{path}: unknown source fields {sorted(missing)}")
    if project:
        body = request_schema(api, operation)
        if (wrapped := wrapped_schema(body)) is not None:
            body = resolve(api, wrapped)
        if unknown := project.keys() - (body.properties or {}).keys():
            raise ValueError(f"{path}: unknown request fields {sorted(unknown)}")
        if absent := set(body.required or []) - project.keys():
            raise ValueError(f"{path}: missing request fields {sorted(absent)}")


def check_sensitivity(name: str, resource: Collection) -> None:
    layout = resource["fieldLayout"]
    for implementation, fields in resource["fieldsByImplementation"].items():
        for key, field in fields.items():
            if field["type"] == "secret" and "secrets" not in layout:
                raise ValueError(
                    f"{name}.{implementation}: no secret binding for {key}"
                )


def check_field_layout(name: str, resource: Collection) -> None:
    if "fieldLayout" not in resource:
        return
    layout = resource["fieldLayout"]
    check_sensitivity(name, resource)
    fields = properties(resource["settings"])
    if "group" in layout:
        group = fields.get(layout["group"], {})
        fields = properties(group.get("additionalProperties", {}))
    names = [layout["selector"], layout["fields"]]
    if "secrets" in layout:
        names.append(layout["secrets"])
    if len(set(names)) != len(names) or set(names) - fields.keys():
        raise ValueError(f"{name}: unknown or duplicate fieldLayout keys")


def check_child(api: OpenAPI, child: Child) -> None:
    path = child["path"]
    _, route = route_for(api, path)
    write = route.post if child["method"] == "POST" else route.put
    if not route.get or not write or "{" not in path:
        raise ValueError(f"{path}: expected keyed child read and write")
    params = {child["parentQuery"]}
    if "groupQuery" in child:
        params.add(child["groupQuery"])
    for operation in [route.get, write]:
        check_parameters(api, path, operation, params, identifier=True)


def check_collection(name: str, resource: Collection, *, custom: bool) -> None:
    # The shared model check already verifies bulk writes for ordered lists.
    if custom or not resource.get("ordered"):
        validation.check_capabilities(name, resource, custom=custom)
    if "parts" in resource and set(resource["parts"]) - wire_fields(resource):
        raise ValueError(f"{name}: invalid part bindings")
    for alias, ref in resource.get("references", {}).items():
        fields = properties(resource["settings"])
        *parents, leaf = alias.split(".")
        for parent in parents:
            fields = properties(fields.get(parent, {}))
        if leaf not in fields or ref["field"] not in fields:
            raise ValueError(f"{name}: invalid reference {alias}")


def check_reads(api: OpenAPI, name: str, resource: Collection, *, custom: bool) -> None:
    if "templatePath" in resource:
        path = resource["templatePath"]
        template = api.paths.get(path)
        if not template or not template.get:
            raise ValueError(f"{name}: missing template GET {path}")
        check_parameters(api, path, template.get, set())
    route = api.paths.get(resource["path"])
    if not route or not route.get:
        raise ValueError(f"{name}: missing collection read")
    query = {resource["keyQuery"]} if "keyQuery" in resource else set()
    if "pagination" in resource:
        query.add(resource["pagination"]["query"])
    check_parameters(api, resource["path"], route.get, query, identifier=custom)


def check_removal(api: OpenAPI, name: str, resource: Collection) -> None:
    if "remove" in resource:
        removal = resource["remove"]
        path, endpoint = route_for(api, removal["path"])
        operation = endpoint.delete if removal["method"] == "DELETE" else endpoint.post
        if not operation or "{" not in path or path != removal["path"]:
            raise ValueError(f"{name}: expected a keyed removal operation")
        check_parameters(api, path, operation, set(), identifier=True)


def check_operations(
    api: OpenAPI, name: str, resource: Collection, *, custom: bool
) -> None:
    check_reads(api, name, resource, custom=custom)
    check_removal(api, name, resource)
    fields = wire_fields(resource)
    if isinstance(resource["identity"], str):
        fields.add(resource["identity"])
    if "insert" in resource:
        check_write(api, resource["insert"], fields, identifier=False)
    if "identifier" in resource:
        fields.add(resource["identifier"])
    if "write" in resource:
        check_write(api, resource["write"], fields)
    for operation in resource.get("parts", {}).values():
        check_write(api, operation, fields)

    for key in resource.get("readParts", []):
        path, route = route_for(api, resource["parts"][key]["path"])
        if not route.get:
            raise ValueError(f"{name}: missing GET {path}")
        check_parameters(api, path, route.get, set(), identifier=True)

    children = resource.get("children", {})
    if children.keys() - fields:
        raise ValueError(f"{name}: invalid child fields")
    for child in children.values():
        check_child(api, child)


def validate(
    api: OpenAPI,
    sections: dict[str, Section],
    resources: dict[str, Collection],
    *,
    handler_kinds: frozenset[str] = frozenset(),
    custom_writes: frozenset[str] = frozenset(),
) -> None:
    for name, section in sections.items():
        validation.section(name, section)
        for key, field in properties(section["settings"]).items():
            if "reference" not in field:
                continue
            target = resources.get(str(field["reference"]))
            if not target or target.get("ordered") or field.get("type") != "integer":
                raise ValueError(f"{name}: invalid settings reference {key}")
        path, route = route_for(api, section["path"])
        read = route.post if section.get("readMethod") == "POST" else route.get
        if not read:
            raise ValueError(f"{name}: missing settings read")
        check_parameters(api, path, read, set(), identifier=path != section["path"])
        check_write(api, section["write"], wire_fields(section))

    for name, resource in resources.items():
        validation.collection(name, resource)
        kind = resource.get("kind")
        if kind is not None and kind not in handler_kinds and kind not in custom_writes:
            raise ValueError(f"{name}: unsupported handler {kind}")
        check_operations(api, name, resource, custom=kind in custom_writes)
        targets = {ref["resource"] for ref in resource.get("references", {}).values()}
        check_field_layout(name, resource)
        targets.update(
            str(field["reference"])
            for implementation_fields in resource.get(
                "fieldsByImplementation", {}
            ).values()
            for field in implementation_fields.values()
            if "reference" in field
        )
        targets.update(resource.get("after", []))
        targets.update(resource.get("requires", {}).values())
        targets.update(resource.get("requiresEnabled", {}).values())
        if missing := targets - resources.keys():
            raise ValueError(f"{name}: unknown reference targets {sorted(missing)}")
        check_collection(name, resource, custom=kind in custom_writes)
    TopologicalSorter(
        {name: set(resource.get("after", [])) for name, resource in resources.items()}
    ).prepare()
