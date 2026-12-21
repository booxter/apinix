from pydantic import BaseModel, Field, TypeAdapter

from apinix_core.model import FieldSchema, Implementations
from apinix_schema.components import mapping
from apinix_servarr.shared import is_secret


class Choice(BaseModel):
    name: str
    value: int


# These widgets store the ID of an entry in another collection.
REFERENCES = {
    "qualityProfile": "qualityprofile",
    "metadataProfile": "metadataprofile",
    "artistTag": "tag",
    "movieTag": "tag",
    "seriesTag": "tag",
}


class ImplementationField(BaseModel):
    name: str
    type: str
    privacy: str = "normal"
    is_float: bool = Field(default=False, alias="isFloat")
    choices: list[Choice] | None = Field(None, alias="selectOptions")
    help_text: str | None = Field(None, alias="helpText")
    help_link: str | None = Field(None, alias="helpLink")

    def describe(self) -> FieldSchema:
        result = self.value_schema()
        result["x-apinix-widget"] = self.type
        result["x-apinix-privacy"] = self.privacy
        if self.help_text:
            result["description"] = self.help_text
        if self.help_link and self.help_link.startswith(("https://", "http://")):
            result["x-apinix-help-link"] = self.help_link
        return result

    def value_schema(self) -> FieldSchema:
        if is_secret(self.type, self.privacy):
            return {"format": "password"}
        if self.type in REFERENCES:
            return {"type": "integer"}
        if self.type == "checkbox":
            return {"type": "boolean"}
        if self.type == "number":
            return {"type": "number" if self.is_float else "integer"}
        if self.choices:
            # Servarr gives the same widget to single and multiple selections.
            return {
                "x-apinix-select-options": [item.model_dump() for item in self.choices],
            }
        return self.widget_schema()

    def widget_schema(self) -> FieldSchema:
        if self.type == "tag":
            return {"type": "array", "items": {"type": "string"}}
        if self.type == "keyValueList":
            return {"type": "array", "items": {}}
        if self.type in {"url", "path", "filePath", "rootFolder", "oAuth"}:
            return {"type": "string"}
        return {}


class Template(BaseModel):
    implementation: str
    fields: list[ImplementationField]


templates = TypeAdapter(list[Template])


def field_schemas(data: object) -> Implementations:
    result: Implementations = {}
    for template in templates.validate_python(data, strict=True):
        name = template.implementation
        fields = {field.name: field.describe() for field in template.fields}
        if len(fields) != len(template.fields):
            raise ValueError(f"{name}: duplicate field names")
        if result.setdefault(name, fields) != fields:
            raise ValueError(f"{name}: presets disagree on implementation fields")

    if not result:
        raise ValueError("No implementation templates found")
    return result


def option(schema: FieldSchema) -> FieldSchema:
    value = schema.copy()
    widget = value.pop("x-apinix-widget")
    value.pop("x-apinix-privacy")
    if value.pop("format", None) == "password":
        value["type"] = "secret"
    elif isinstance(widget, str) and widget in REFERENCES:
        value["reference"] = REFERENCES[widget]
    value.setdefault("type", "any")
    if value.get("items") == {}:
        value["items"] = {"type": "any"}
    if "x-apinix-help-link" in value:
        value["helpLink"] = value.pop("x-apinix-help-link")
    if "x-apinix-select-options" in value:
        value["selectOptions"] = value.pop("x-apinix-select-options")
    return value


def implementations(data: object) -> Implementations:
    return {
        name: {key: option(mapping(value)) for key, value in mapping(fields).items()}
        for name, fields in mapping(data).items()
    }
