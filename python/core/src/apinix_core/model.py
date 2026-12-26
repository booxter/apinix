from typing import Literal, NotRequired, TypedDict

from apinix_core.contract import (
    ApiPath,
    Child,
    FieldLayout,
    IdentifierType,
    Pagination,
    Removal,
    Write,
)

type FieldSchema = dict[str, object]
type FieldsByImplementation = dict[str, dict[str, FieldSchema]]


class Section(TypedDict):
    path: ApiPath
    readMethod: NotRequired[Literal["GET", "POST"]]
    envelope: NotRequired[str]
    identifierType: NotRequired[IdentifierType]
    settings: FieldSchema
    write: NotRequired[Write]
    lists: NotRequired[dict[str, str]]
    partial: NotRequired[bool]
    replaceFields: NotRequired[list[str]]
    restart: NotRequired[bool]


class Reference(TypedDict):
    resource: str
    field: str
    many: bool


class CollectionOptions(TypedDict, total=False):
    fixedKeys: bool
    identifier: str
    insert: Write
    remove: Removal
    children: dict[str, Child]
    parts: dict[str, Write]
    readParts: list[str]
    keyQuery: str
    unorderedIdentity: list[str]
    optionalIdentity: list[str]
    ordered: bool
    rankField: str
    identityOnly: bool
    pagination: Pagination
    templatePath: ApiPath
    kind: str
    fieldsByImplementation: FieldsByImplementation
    fieldLayout: FieldLayout
    choices: dict[str, list[str]]
    examples: dict[str, list[dict[str, str]]]
    references: dict[str, Reference]
    requires: dict[str, str]
    requiresEnabled: dict[str, str]
    after: list[str]


class Collection(Section, CollectionOptions):
    identity: str | list[str]
    pattern: str
    create: bool
    # This is a JSON key, independent of dict.update().
    update: bool  # ty: ignore[incompatible-attribute-override]
