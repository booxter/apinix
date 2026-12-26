from openapi_pydantic.v3.v3_0 import OpenAPI
from pydantic import BaseModel, TypeAdapter

from apinix_core.model import Collection, Section
from apinix_schema.fields import properties
from apinix_schema.openapi import response_media

SONARR_V5 = 5


class Language(BaseModel):
    id: int
    name: str


class Locale(BaseModel):
    value: str
    name: str


def inventory(api: OpenAPI, path: str) -> object:
    operation = api.paths[path].get
    if not operation:
        raise ValueError(f"Missing GET {path}")
    return response_media(operation).example


def locale_codes(data: object) -> dict[str, str]:
    locales = TypeAdapter(list[Locale]).validate_python(data, strict=True)
    codes = {item.name: item.value for item in locales}
    if not codes or len(codes) != len(locales) or codes.keys() & set(codes.values()):
        raise ValueError("Missing or ambiguous UI locales")
    return codes


def language_ids(data: object) -> dict[str, int]:
    languages = TypeAdapter(list[Language]).validate_python(data, strict=True)
    ids = {item.name: item.id for item in languages}
    if not ids or len(ids) != len(languages) or len(set(ids.values())) != len(ids):
        raise ValueError("Missing or ambiguous languages")
    return ids


def language_choices(
    api: OpenAPI,
    version: int,
    sections: dict[str, Section],
    resources: dict[str, Collection],
) -> None:
    locales = f"/api/v{version}/localization/options"
    if locales in api.paths:
        ui = properties(sections["ui"]["settings"])
        ui["uiLanguage"]["namedIds"] = locale_codes(inventory(api, locales))
        return

    path = f"/api/v{version}/language"
    if path not in api.paths:
        return
    ids = language_ids(inventory(api, path))

    # UI and metadata reject the special choices Any, Original and Unknown.
    specific = {name: value for name, value in ids.items() if value > 0}
    for section, key in (
        ("ui", "uiLanguage"),
        ("ui", "movieInfoLanguage"),
        ("metadata", "preferredMetadataLanguage"),
    ):
        if section in sections:
            fields = properties(sections[section]["settings"])
            if key in fields:
                fields[key]["namedIds"] = specific

    # Sonarr v5 rejects special languages on import lists. Its v3 API
    # accepts them but ignores changes to the deprecated language profile.
    for resource, choices in (
        ("qualityprofile", ids),
        ("importlist", specific if version == SONARR_V5 else ids),
    ):
        if resource in resources:
            fields = properties(resources[resource]["settings"])
            if "language" in fields:
                fields["language"]["namedIds"] = choices
