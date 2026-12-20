from typing import Literal, NotRequired, TypedDict

type IdentifierType = Literal["integer", "string"]


class Write(TypedDict):
    method: Literal["POST", "PUT"]
    path: str
    query: NotRequired[dict[str, str]]
    constants: NotRequired[dict[str, str]]
    # Either project a JSON object or send one field as the entire body.
    project: NotRequired[dict[str, str]]
    body: NotRequired[str]


class Variant(TypedDict):
    discriminator: str
    fields: str
    name: str
    value: str
    member: NotRequired[str]
    omit: NotRequired[list[str]]
    secrets: NotRequired[str]
    group: NotRequired[str]


class Pagination(TypedDict):
    query: str
    page: str
    total: str


class Child(TypedDict):
    # The last declaration key selects the path. An outer key can scope it.
    path: str
    method: Literal["POST", "PUT"]
    parentQuery: str
    groupQuery: NotRequired[str]
