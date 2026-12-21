"""Compare the supported resource operations with the complete API."""

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.model import Collection, Section


def managed_routes(
    sections: dict[str, Section], resources: dict[str, Collection]
) -> set[str]:
    managed = {
        f"{item.get('readMethod', 'GET')} {item['path']}"
        for item in [*sections.values(), *resources.values()]
    }
    writes = [section["write"] for section in sections.values()]
    for resource in resources.values():
        if "remove" in resource:
            removal = resource["remove"]
            managed.add(f"{removal['method']} {removal['path']}")
        if "write" in resource:
            writes.append(resource["write"])
        if "insert" in resource:
            writes.append(resource["insert"])
        writes.extend(resource.get("parts", {}).values())
        for key in resource.get("readParts", []):
            managed.add(f"GET {resource['parts'][key]['path']}")
    managed.update(f"{write['method']} {write['path']}" for write in writes)
    return managed


def operations(api: OpenAPI) -> set[str]:
    return {
        f"{method.upper()} {path}"
        for path, route in api.paths.items()
        for method in (
            "get",
            "post",
            "put",
            "patch",
            "delete",
            "head",
            "options",
            "trace",
        )
        if getattr(route, method)
    }
