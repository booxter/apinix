from pydantic import BaseModel, Field, TypeAdapter


class ProviderField(BaseModel):
    name: str
    type: str
    privacy: str = "normal"
    is_float: bool = Field(False, alias="isFloat")
    value: object = None

    def setting_type(self) -> str:
        if self.privacy != "normal" or self.type == "password":
            return "secret"
        if self.type == "checkbox":
            return "boolean"
        if self.type == "number":
            return "number" if self.is_float else "integer"

        # A textbox may hold a port or a list of addresses. Inspect the
        # shape of its default without copying any values into the schema.
        if isinstance(self.value, list) or self.type in {"tag", "keyValueList"}:
            return "array"
        if type(self.value) is int:
            return "integer"
        if self.type in {"textbox", "url", "path", "filePath", "oAuth"}:
            return "string"
        # Dynamic selectors may only supply choices after authentication.
        return "any"


class Template(BaseModel):
    implementation: str
    fields: list[ProviderField]


templates = TypeAdapter(list[Template])


def implementations(data: object) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for template in templates.validate_python(data, strict=True):
        name = template.implementation
        fields = {field.name: field.setting_type() for field in template.fields}
        if len(fields) != len(template.fields):
            raise ValueError(f"{name}: duplicate field names")
        if result.setdefault(name, fields) != fields:
            raise ValueError(f"{name}: presets disagree on implementation fields")

    if not result:
        raise ValueError("No provider templates found")
    return result
