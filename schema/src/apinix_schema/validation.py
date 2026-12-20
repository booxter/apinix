from openapi_pydantic.v3.v3_0 import OpenAPI, Operation, Parameter, PathItem

from .contract import Write
from .model import Collection, Section


def route_for(api: OpenAPI, path: str) -> PathItem:
    if path in api.paths:
        return api.paths[path]
    # Some configuration stores expose one named endpoint per registered key.
    parent, _, key = path.rpartition("/")
    if key and "{" not in key:
        for template, route in api.paths.items():
            base, _, field = template.rpartition("/")
            if base == parent and field.startswith("{") and field.endswith("}"):
                return route
    raise ValueError(f"Missing route: {path}")


def check_query(
    path: str, route: PathItem, operation: Operation, bound: set[str]
) -> None:
    parameters = (route.parameters or []) + (operation.parameters or [])
    query = [
        p for p in parameters if isinstance(p, Parameter) and p.param_in == "query"
    ]
    if unknown := bound - {p.name for p in query}:
        raise ValueError(f"{path}: unknown parameters {sorted(unknown)}")
    if missing := {p.name for p in query if p.required} - bound:
        raise ValueError(f"{path}: missing parameters {sorted(missing)}")


def check_write(api: OpenAPI, write: Write) -> None:
    path = write["path"]
    route = route_for(api, path)
    operation = route.put if write["method"] == "PUT" else route.post
    if not operation:
        raise ValueError(f"Missing {write['method']} {path}")
    bound = set(write.get("query", {})) | set(write.get("constants", {}))
    check_query(path, route, operation, bound)
    if "body" in write and "project" in write:
        raise ValueError(f"{path}: ambiguous request body")


def validate(
    api: OpenAPI, sections: dict[str, Section], resources: dict[str, Collection]
) -> None:
    for name, section in sections.items():
        if "write" not in section:
            raise ValueError(f"{name}: missing settings update")
        if not route_for(api, section["path"]).get:
            raise ValueError(f"{name}: missing settings read")
        check_write(api, section["write"])

    for name, resource in resources.items():
        route = api.paths.get(resource["path"])
        if not route or not route.get:
            raise ValueError(f"{name}: missing collection read")
        query = {resource["keyQuery"]} if "keyQuery" in resource else set()
        check_query(resource["path"], route, route.get, query)
        if "insert" in resource:
            check_write(api, resource["insert"])
        if "write" in resource:
            check_write(api, resource["write"])
        for operation in resource.get("parts", {}).values():
            check_write(api, operation)
        targets = {ref["resource"] for ref in resource.get("references", {}).values()}
        targets.update(resource.get("requires", {}).values())
        if missing := targets - resources.keys():
            raise ValueError(f"{name}: unknown reference targets {sorted(missing)}")
