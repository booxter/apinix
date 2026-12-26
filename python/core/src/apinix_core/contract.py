from typing import Annotated, Literal, NotRequired, TypedDict

from msgspec import Meta

type ApiPath = Annotated[str, Meta(pattern=r"^/([^/]|$)")]
type FieldName = Annotated[str, Meta(min_length=1)]
type IdentifierType = Literal["integer", "string"]


class Removal(TypedDict):
    method: Literal["DELETE", "POST"]
    path: ApiPath


class Write(TypedDict):
    method: Literal["POST", "PUT", "PATCH"]
    path: ApiPath
    query: NotRequired[dict[str, str]]
    constants: NotRequired[dict[str, str]]
    # Either project a JSON object or send one field as the entire body.
    project: NotRequired[dict[str, str]]
    body: NotRequired[str]
    omit: NotRequired[list[FieldName]]


class FieldLayout(TypedDict):
    """Map declared fields.url to an API record like {"name": "url", "value": ...}."""

    selector: FieldName
    fields: FieldName
    name: FieldName
    value: FieldName
    member: NotRequired[FieldName]
    omit: NotRequired[list[str]]
    secrets: NotRequired[FieldName]
    group: NotRequired[FieldName]
    templateSelector: NotRequired[FieldName]


class Pagination(TypedDict):
    query: str
    page: str
    total: str
    metadata: NotRequired[FieldName]
    offset: NotRequired[bool]


class Child(TypedDict):
    # The last declaration key selects the path. An outer key can scope it.
    path: ApiPath
    method: Literal["POST", "PUT"]
    parentQuery: str
    groupQuery: NotRequired[str]
