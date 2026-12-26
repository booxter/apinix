from pydantic import BaseModel, Field, TypeAdapter

from apinix_core.model import FieldsByImplementation, FieldSchema
from apinix_schema.components import mapping
from apinix_schema.enrich import child
from apinix_schema.fields import properties
from apinix_servarr.shared import IMPORT_ACTIONS, IMPORT_PROVIDERS, is_secret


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


def variant(key: str, name: str, fields: FieldSchema) -> FieldSchema:
    """Use a single allowed property value to distinguish inline oneOf branches."""
    return {
        "type": "object",
        "required": [key],
        "properties": {key: {"type": "string", "enum": [name]}, **fields},
    }


class TemplateField(BaseModel):
    name: str
    type: str
    privacy: str = "normal"
    is_float: bool = Field(default=False, alias="isFloat")
    choices: list[Choice] | None = Field(None, alias="selectOptions")
    action: str | None = Field(None, alias="selectOptionsProviderAction")
    help_text: str | None = Field(None, alias="helpText")
    help_link: str | None = Field(None, alias="helpLink")

    def describe(self) -> FieldSchema:
        value = self.value_schema()
        if self.help_text:
            value["description"] = self.help_text
        if self.help_link and self.help_link.startswith(("https://", "http://")):
            value["externalDocs"] = {"url": self.help_link}
        fields: FieldSchema = {
            "type": {"type": "string", "enum": [self.type]},
            "value": value,
        }
        if self.action:
            fields["selectOptionsProviderAction"] = {
                "type": "string",
                "enum": [self.action],
            }
        if self.choices and not is_secret(self.type, self.privacy):
            # The same selector can accept one ID or many. Publish the choices
            # on the actual selectOptions property without constraining value.
            fields["selectOptions"] = {
                "type": "array",
                "items": {"type": "object"},
                "example": [item.model_dump() for item in self.choices],
            }
        return variant("name", self.name, fields)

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
            return {}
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
    fields: list[TemplateField]


templates = TypeAdapter(list[Template])


def describe_templates(data: object) -> FieldSchema:
    result: dict[str, FieldSchema] = {}
    for template in templates.validate_python(data, strict=True):
        name = template.implementation
        fields = {field.name: field.describe() for field in template.fields}
        if len(fields) != len(template.fields):
            raise ValueError(f"{name}: duplicate field names")
        entries: FieldSchema = {"type": "array", "items": {}}
        if fields:
            entries["items"] = {"oneOf": [fields[key] for key in sorted(fields)]}
        else:
            entries["maxItems"] = 0
        model = variant("implementation", name, {"fields": entries})
        if result.setdefault(name, model) != model:
            raise ValueError(f"{name}: presets disagree on implementation fields")

    if not result:
        raise ValueError("No implementation templates found")
    return {"oneOf": list(result.values())}


def single_enum_value(field: FieldSchema) -> str:
    match field.get("enum"):
        case [str(name)]:
            return name
        case _:
            raise ValueError("Expected a single variant name")


def index_variants(model: FieldSchema, key: str) -> dict[str, FieldSchema]:
    branches = model.get("oneOf")
    if not isinstance(branches, list) or not branches:
        raise ValueError(f"Missing {key} variants")
    result: dict[str, FieldSchema] = {}
    for branch in branches:
        fields = properties(branch)
        name = single_enum_value(fields[key])
        if name in result:
            raise ValueError(f"Duplicate {key}: {name}")
        result[name] = dict(fields)
    return result


def translate_field(fields: FieldSchema, action: str | None = None) -> FieldSchema:
    value = child(fields, "value").copy()
    widget = single_enum_value(child(fields, "type"))
    if value.pop("format", None) == "password":
        value["type"] = "secret"
    elif action:
        provider = child(fields, "selectOptionsProviderAction")
        if widget != "select" or single_enum_value(provider) != action:
            raise ValueError(f"Expected a selector backed by {action}")
        value.update(
            type="array",
            items={"type": "integer"},
            dynamicChoices={"source": action},
        )
    elif widget in REFERENCES:
        value["reference"] = REFERENCES[widget]
    value.setdefault("type", "any")
    if value.get("items") == {}:
        value["items"] = {"type": "any"}
    if "externalDocs" in value:
        value["helpLink"] = mapping(value.pop("externalDocs"))["url"]
    if "selectOptions" in fields:
        value["selectOptions"] = child(fields, "selectOptions")["example"]
    return value


def fields_by_implementation(
    model: FieldSchema, *, resource: str | None = None
) -> FieldsByImplementation:
    result: FieldsByImplementation = {}
    for name, branch in index_variants(model, "implementation").items():
        fields = child(branch, "fields")
        if fields.get("maxItems") == 0:
            result[name] = {}
            continue
        entries = index_variants(child(fields, "items"), "name")
        actions = (
            IMPORT_ACTIONS
            if resource == "importlist" and name in IMPORT_PROVIDERS
            else {}
        )
        result[name] = {
            key: translate_field(entry, actions.get(key))
            for key, entry in entries.items()
        }
    return result
