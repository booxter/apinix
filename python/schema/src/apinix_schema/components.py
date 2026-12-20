"""Project selected JSON Schema definitions into OpenAPI 3.0 components."""

from dataclasses import dataclass

type Schema = dict[str, object]


def mapping(value: object) -> Schema:
    if not isinstance(value, dict):
        raise TypeError("Expected a JSON object")
    return value


@dataclass
class Components:
    definitions: Schema
    schemas: Schema
    source: dict[str, str]

    def reference(self, name: str) -> dict[str, str]:
        key = f"Discovered{name}"
        provenance = {**self.source, "symbol": name}
        if key in self.schemas:
            if mapping(self.schemas[key]).get("x-apinix-source") != provenance:
                raise ValueError(f"Conflicting OpenAPI component: {key}")
        else:
            # Reserve the name before following recursive references.
            component: Schema = {"x-apinix-source": provenance}
            self.schemas[key] = component
            component.update(self.project(mapping(self.definitions[name])))
        return {"$ref": f"#/components/schemas/{key}"}

    def project(self, model: Schema) -> Schema:
        """Keep field types without imposing storage requirements on the wire."""
        supported = {
            "type",
            "enum",
            "description",
            "format",
            "properties",
            "items",
            "required",
            "additionalProperties",
        }
        if set(model) == {"$ref"}:
            ref = model["$ref"]
            if not isinstance(ref, str) or not ref.startswith("#/definitions/"):
                raise ValueError(f"Expected a local definition, got {ref}")
            return dict(self.reference(ref.removeprefix("#/definitions/")))

        if unknown := model.keys() - supported:
            raise ValueError(f"Unsupported schema keywords: {sorted(unknown)}")
        result = {
            key: model[key]
            for key in ("type", "enum", "description", "format")
            if key in model
        }
        if "properties" in model:
            result["properties"] = {
                key: self.project(mapping(value))
                for key, value in mapping(model["properties"]).items()
            }
        if "items" in model:
            result["items"] = self.project(mapping(model["items"]))
        return result
