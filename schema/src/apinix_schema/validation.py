from openapi_pydantic.v3.v3_0 import OpenAPI, Parameter

from .model import Collection, Section, Write


def check_write(api: OpenAPI, write: Write) -> None:
    path = write["path"]
    route = api.paths.get(path)
    if not route:
        raise ValueError(f"Missing route: {path}")
    operation = route.put if write["method"] == "PUT" else route.post
    if not operation:
        raise ValueError(f"Missing {write['method']} {path}")
    parameters = (route.parameters or []) + (operation.parameters or [])
    names = {p.name for p in parameters if isinstance(p, Parameter)}
    bound = set(write.get("query", {})) | set(write.get("constants", {}))
    if missing := bound - names:
        raise ValueError(f"{path}: unknown parameters {sorted(missing)}")
    if "body" in write and "project" in write:
        raise ValueError(f"{path}: ambiguous request body")


def validate(
    api: OpenAPI, sections: dict[str, Section], resources: dict[str, Collection]
) -> None:
    for name, section in sections.items():
        if "write" not in section:
            raise ValueError(f"{name}: missing settings update")
        # Factories specialize a single upstream route for each registered key.
        if section["path"] in api.paths:
            check_write(api, section["write"])

    for name, resource in resources.items():
        route = api.paths.get(resource["path"])
        if not route or not route.get:
            raise ValueError(f"{name}: missing collection read")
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
