from typing import NotRequired, TypedDict

from .contract import Child, Pagination, Variant, Write

type FieldSchema = dict[str, object]
type Implementations = dict[str, dict[str, FieldSchema]]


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
    # This is a JSON key, independent of dict.update().
    update: bool  # ty: ignore[incompatible-attribute-override]
    identifier: NotRequired[str]
    insert: NotRequired[Write]
    children: NotRequired[dict[str, Child]]
    parts: NotRequired[dict[str, Write]]
    keyQuery: NotRequired[str]
    envelope: NotRequired[str]
    identityOnly: NotRequired[bool]
    pagination: NotRequired[Pagination]
    template: NotRequired[str]
    kind: NotRequired[str]
    implementations: NotRequired[Implementations]
    variant: NotRequired[Variant]
    choices: NotRequired[dict[str, list[str]]]
    protocols: NotRequired[list[dict[str, str]]]
    references: NotRequired[dict[str, Reference]]
    requires: NotRequired[dict[str, str]]
    after: NotRequired[list[str]]
