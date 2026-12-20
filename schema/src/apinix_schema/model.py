from typing import Literal, NotRequired, TypedDict

type FieldSchema = dict[str, object]
type Implementations = dict[str, dict[str, FieldSchema]]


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
    secrets: NotRequired[str]
    group: NotRequired[str]


class Section(TypedDict):
    path: str
    settings: FieldSchema
    write: NotRequired[Write]
    lists: NotRequired[dict[str, str]]


class Reference(TypedDict):
    resource: str
    field: str
    many: bool


class Collection(Section):
    identity: str | list[str]
    pattern: str
    create: bool
    update: bool
    identifier: NotRequired[str]
    insert: NotRequired[Write]
    parts: NotRequired[dict[str, Write]]
    keyQuery: NotRequired[str]
    envelope: NotRequired[str]
    identityOnly: NotRequired[bool]
    paged: NotRequired[bool]
    template: NotRequired[str]
    kind: NotRequired[str]
    implementations: NotRequired[Implementations]
    variant: NotRequired[Variant]
    choices: NotRequired[dict[str, list[str]]]
    protocols: NotRequired[list[dict[str, str]]]
    references: NotRequired[dict[str, Reference]]
    requires: NotRequired[dict[str, str]]
    after: NotRequired[list[str]]
