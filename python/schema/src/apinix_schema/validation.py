import re
from graphlib import TopologicalSorter

from openapi_pydantic.v3.v3_0 import OpenAPI, Operation, Parameter, PathItem

from apinix_core import validation
from apinix_core.contract import Child, Write
from apinix_core.model import Collection, Section

from .fields import properties
from .openapi import request_schema, resolve, wrapped_schema, write_operation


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
    path: str,
    route: PathItem,
    operation: Operation,
    bound: set[str],
    *,
    identifier: bool = False,
) -> None:
    parameters = (route.parameters or []) + (operation.parameters or [])
    slots = re.findall(r"\{(\w+)\}", path)
    declared = {
        p.name for p in parameters if isinstance(p, Parameter) and p.param_in == "path"
    }
    if len(slots) > int(identifier) or set(slots) != declared:
        raise ValueError(f"{path}: invalid path bindings")
    query = [
        p for p in parameters if isinstance(p, Parameter) and p.param_in == "query"
    ]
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
        template, route, operation, bound, identifier=identifier or template != path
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
    variant = resource["variant"]
    for implementation, fields in resource["implementations"].items():
        for key, field in fields.items():
            if field["type"] == "secret" and "secrets" not in variant:
                raise ValueError(
                    f"{name}.{implementation}: no secret binding for {key}"
                )


def check_variant(name: str, resource: Collection) -> None:
    if "variant" not in resource:
        return
    variant = resource["variant"]
    if not resource.get("template"):
        raise ValueError(f"{name}: missing templates")
    check_sensitivity(name, resource)
    fields = properties(resource["settings"])
    if "group" in variant:
        if "secrets" in variant:
            raise ValueError(f"{name}: unsupported grouped credentials")
        group = fields.get(variant["group"], {})
        fields = properties(group.get("additionalProperties", {}))
    names = [variant["discriminator"], variant["fields"]]
    if "secrets" in variant:
        names.append(variant["secrets"])
    if len(set(names)) != len(names) or set(names) - fields.keys():
        raise ValueError(f"{name}: invalid variant fields")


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
        check_parameters(path, route, operation, params, identifier=True)


def check_collection(name: str, resource: Collection, *, custom: bool) -> None:
    insert = "insert" in resource
    update = "write" in resource or bool(
        resource.get("parts") or resource.get("children")
    )
    # A fully custom adapter owns the complete lifecycle.
    if custom and (insert or update or not resource.get("kind")):
        raise ValueError(f"{name}: conflicting custom lifecycle")
    if not custom and (insert, update) != (resource["create"], resource["update"]):
        raise ValueError(f"{name}: capabilities disagree with operations")
    if "parts" in resource and (
        "write" in resource or set(resource["parts"]) - wire_fields(resource)
    ):
        raise ValueError(f"{name}: invalid part bindings")
    if resource.get("identityOnly") and (
        resource["update"] or not isinstance(resource["identity"], str)
    ):
        raise ValueError(f"{name}: invalid identity-only collection")
    for alias, ref in resource.get("references", {}).items():
        fields = properties(resource["settings"])
        *parents, leaf = alias.split(".")
        for parent in parents:
            fields = properties(fields.get(parent, {}))
        if leaf not in fields or ref["field"] not in fields:
            raise ValueError(f"{name}: invalid reference {alias}")


def check_reads(api: OpenAPI, name: str, resource: Collection, *, custom: bool) -> None:
    if "template" in resource:
        path = resource["template"]
        template = api.paths.get(path)
        if not template or not template.get:
            raise ValueError(f"{name}: missing template GET {path}")
        check_parameters(path, template, template.get, set())
    route = api.paths.get(resource["path"])
    if not route or not route.get:
        raise ValueError(f"{name}: missing collection read")
    query = {resource["keyQuery"]} if "keyQuery" in resource else set()
    if "pagination" in resource:
        query.add(resource["pagination"]["query"])
    check_parameters(resource["path"], route, route.get, query, identifier=custom)


def check_removal(api: OpenAPI, name: str, resource: Collection) -> None:
    if "remove" in resource:
        removal = resource["remove"]
        path, endpoint = route_for(api, removal["path"])
        operation = endpoint.delete if removal["method"] == "DELETE" else endpoint.post
        if not operation or "{" not in path or path != removal["path"]:
            raise ValueError(f"{name}: expected a keyed removal operation")
        check_parameters(path, endpoint, operation, set(), identifier=True)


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
        check_parameters(path, route, route.get, set(), identifier=True)

    children = resource.get("children", {})
    if children and (
        not isinstance(resource["identity"], str)
        or children.keys() - fields
        or children.keys() & resource.get("parts", {}).keys()
    ):
        raise ValueError(f"{name}: invalid child fields")
    for child in children.values():
        check_child(api, child)


def validate(
    api: OpenAPI,
    sections: dict[str, Section],
    resources: dict[str, Collection],
    *,
    adapters: frozenset[str] = frozenset(),
    custom_writes: frozenset[str] = frozenset(),
) -> None:
    for name, section in sections.items():
        validation.section(name, section)
        path, route = route_for(api, section["path"])
        read = route.post if section.get("readMethod") == "POST" else route.get
        if not read:
            raise ValueError(f"{name}: missing settings read")
        check_parameters(path, route, read, set(), identifier=path != section["path"])
        check_write(api, section["write"], wire_fields(section))

    for name, resource in resources.items():
        validation.collection(name, resource)
        kind = resource.get("kind")
        if kind is not None and kind not in adapters and kind not in custom_writes:
            raise ValueError(f"{name}: unsupported adapter {kind}")
        check_operations(api, name, resource, custom=kind in custom_writes)
        targets = {ref["resource"] for ref in resource.get("references", {}).values()}
        check_variant(name, resource)
        targets.update(
            str(field["reference"])
            for template in resource.get("implementations", {}).values()
            for field in template.values()
            if "reference" in field
        )
        targets.update(resource.get("after", []))
        targets.update(resource.get("requires", {}).values())
        if missing := targets - resources.keys():
            raise ValueError(f"{name}: unknown reference targets {sorted(missing)}")
        check_collection(name, resource, custom=kind in custom_writes)
    TopologicalSorter(
        {name: set(resource.get("after", [])) for name, resource in resources.items()}
    ).prepare()
