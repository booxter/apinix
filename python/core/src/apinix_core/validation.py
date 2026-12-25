"""Check the generated contract at discovery and when loading a declaration."""

import msgspec

from .contract import Write
from .model import Collection, CollectionOptions, Section


def decode[T](name: str, value: object, model: type[T]) -> T:
    try:
        result = msgspec.convert(value, type=model)
    except msgspec.ValidationError as error:
        raise ValueError(f"{name}: {error}") from error
    # TypedDict conversion discards unknown keys, including misspelled bindings.
    if result != value:
        raise ValueError(f"{name}: unknown contract field")
    return result


def check_write(write: Write) -> None:
    path = write["path"]
    if set(write.get("query", {})) & set(write.get("constants", {})):
        raise ValueError(f"{path}: duplicate query binding")
    if len({"body", "project", "omit"}.intersection(write)) > 1:
        raise ValueError(f"{path}: ambiguous request body")


def section(name: str, value: object) -> Section:
    result = decode(name, value, Section)
    if "write" not in result:
        raise ValueError(f"{name}: missing settings update")
    write = result["write"]
    check_write(write)
    if result.get("partial") and (
        "{" in write["path"] or {"query", "body", "project"} & write.keys()
    ):
        raise ValueError(f"{name}: partial writes require an unbound object body")
    return result


def capabilities(options: CollectionOptions, write: Write | None) -> tuple[bool, bool]:
    create = "insert" in options
    update = write is not None or bool(options.get("parts") or options.get("children"))
    return create, update


def check_capabilities(name: str, spec: Collection, *, custom: bool = False) -> None:
    create, update = capabilities(spec, spec.get("write"))
    if custom:
        if create or update or not spec.get("kind"):
            raise ValueError(f"{name}: conflicting custom lifecycle")
    elif (create, update) != (spec["create"], spec["update"]):
        raise ValueError(f"{name}: capabilities disagree with operations")


def check_variant(name: str, result: Collection) -> None:
    if "variant" not in result:
        if "implementations" in result:
            raise ValueError(f"{name}: missing variant")
        return
    variant = result["variant"]
    if variant["name"] == variant["value"] or ("group" in variant) != (
        "member" in variant
    ):
        raise ValueError(f"{name}: invalid variant storage")
    if not result.get("implementations"):
        raise ValueError(f"{name}: missing implementations")


def check_identity(name: str, result: Collection) -> None:
    identity = result["identity"]
    if not identity:
        raise ValueError(f"{name}: empty identity")
    optional = result.get("optionalIdentity", [])
    if optional and (isinstance(identity, str) or set(optional) - set(identity)):
        raise ValueError(f"{name}: invalid optional identity fields")
    unordered = result.get("unorderedIdentity", [])
    if unordered and (isinstance(identity, str) or set(unordered) - set(identity)):
        raise ValueError(f"{name}: invalid unordered identity fields")


def check_read_mode(name: str, result: Collection) -> None:
    if result.get("readMethod", "GET") != "GET":
        raise ValueError(f"{name}: collections require GET")
    if result.get("keyed") and (
        result.get("ordered") or not isinstance(result["identity"], str)
    ):
        raise ValueError(f"{name}: keyed entries require a single named identity")
    if result.get("ordered") and (
        not isinstance(result["identity"], list)
        or not result.get("write")
        or result.get("insert") != result.get("write")
        or result.get("references")
    ):
        raise ValueError(f"{name}: expected one bulk write and composite identity")
    if "pagination" in result and "envelope" not in result:
        raise ValueError(f"{name}: paginated responses require an envelope")
    if "keyQuery" in result and "envelope" in result:
        raise ValueError(f"{name}: conflicting read modes")


def collection(name: str, value: object) -> Collection:
    result = decode(name, value, Collection)
    check_identity(name, result)
    check_read_mode(name, result)
    # Ordered collections always use the bulk endpoint and bypass family adapters.
    if result.get("ordered"):
        check_capabilities(name, result)
    check_variant(name, result)
    for child in result.get("children", {}).values():
        if child.get("groupQuery") == child["parentQuery"]:
            raise ValueError(f"{name}: conflicting child parameters")
    if "insert" in result:
        check_write(result["insert"])
    if "write" in result:
        check_write(result["write"])
    for key in result.get("readParts", []):
        part = result.get("parts", {}).get(key)
        if (
            not part
            or part.get("body") != key
            or not isinstance(result["identity"], str)
        ):
            raise ValueError(f"{name}: invalid readable part {key}")
    for part in result.get("parts", {}).values():
        check_write(part)
    return result
