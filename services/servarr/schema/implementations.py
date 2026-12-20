from pydantic import BaseModel, Field, TypeAdapter

from ..model import FieldSchema, Implementations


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
    value: object = None

    def describe(self) -> FieldSchema:
        result = self.value_schema()
        if self.help_text:
            result["description"] = self.help_text
        if self.help_link and self.help_link.startswith(("https://", "http://")):
            result["helpLink"] = self.help_link
        return result

    def value_schema(self) -> FieldSchema:
        # Several providers report their API key as a normal textbox.
        if (
            self.privacy != "normal"
            or self.type == "password"
            or self.name.casefold() == "apikey"
        ):
            return {"type": "secret"}
        if self.type in REFERENCES:
            return {"type": "integer", "reference": REFERENCES[self.type]}
        if self.type == "checkbox":
            return {"type": "boolean"}
        if self.type == "number":
            return {"type": "number" if self.is_float else "integer"}
        if self.choices:
            return self.choice_schema(self.choices)
        return self.infer_schema()

    def choice_schema(self, choices: list[Choice]) -> FieldSchema:
        choice: FieldSchema = {
            "type": "integer",
            "enum": [item.value for item in choices],
            "enumNames": [item.name for item in choices],
        }
        if isinstance(self.value, list):
            return {"type": "array", "items": choice}
        return choice

    def infer_schema(self) -> FieldSchema:
        # A textbox may hold a port or a list. Inspect the shape of the
        # default without copying any configured values into the schema.
        if isinstance(self.value, list) or self.type in {"tag", "keyValueList"}:
            return {"type": "array", "items": {"type": self.item_type()}}
        if type(self.value) is int:
            return {"type": "integer"}
        if self.type in {"textbox", "url", "path", "filePath", "rootFolder", "oAuth"}:
            return {"type": "string"}
        # Dynamic selectors may only supply choices after authentication.
        return {"type": "any"}

    def item_type(self) -> str:
        if self.type == "tag":
            return "string"
        if isinstance(self.value, list) and self.value:
            if all(type(item) is int for item in self.value):
                return "integer"
            if all(isinstance(item, str) for item in self.value):
                return "string"
        return "any"


class Template(BaseModel):
    implementation: str
    fields: list[ImplementationField]


templates = TypeAdapter(list[Template])


def implementations(data: object) -> Implementations:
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
