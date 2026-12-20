from typing import NotRequired, TypedDict

type FieldSchema = dict[str, object]
type Implementations = dict[str, dict[str, FieldSchema]]


class Section(TypedDict):
    path: str
    settings: FieldSchema
    writePath: NotRequired[str]


class Reference(TypedDict):
    resource: str
    field: str
    many: bool


class Collection(Section):
    identity: str | list[str]
    pattern: str
    create: bool
    update: bool
    template: NotRequired[str]
    kind: NotRequired[str]
    implementations: NotRequired[Implementations]
    implementationGroup: NotRequired[str]
    choices: NotRequired[dict[str, list[str]]]
    protocols: NotRequired[list[dict[str, str]]]
    references: NotRequired[dict[str, Reference]]
    requires: NotRequired[dict[str, str]]
    after: NotRequired[list[str]]
