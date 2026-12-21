"""Read only schemas installed with the selected adapter."""

import re
from dataclasses import dataclass
from pathlib import Path

import msgspec

from .runner import ADAPTERS


class Release(msgspec.Struct):
    available: list[int | None]
    tested: list[int | None]
    default: int | None


class Service(msgspec.Struct, rename="camel"):
    family: str
    package_version: str
    releases: dict[str, Release]


def root_for(family: str) -> Path:
    adapter = ADAPTERS[family]
    if adapter.dist is None:
        raise ValueError(f"Missing installed adapter {family}")
    return Path(str(adapter.dist.locate_file(adapter.module.split(".")[0])))


def catalog() -> dict[str, Service]:
    result: dict[str, Service] = {}
    for adapter in ADAPTERS:
        directory = root_for(adapter.name).joinpath("catalog")
        index = directory.joinpath("index.json")
        if index.is_file():
            result.update(
                msgspec.json.decode(index.read_bytes(), type=dict[str, Service])
            )
    return result


def version_key(version: str) -> list[tuple[int, str | int]]:
    # Nix compares dot/dash separated numeric and text components. Only
    # "pre" sorts before the end of a version.
    parts: list[tuple[int, str | int]] = []
    for part in re.findall(r"[0-9]+|[^0-9.-]+", version):
        if part.isascii() and part.isdecimal():
            parts.append((3, int(part)))
        else:
            parts.append((0 if part == "pre" else 2, part))
    return [*parts, (1, "")]


def select_version(available: list[str], version: str, *, strict: bool) -> str:
    if version in available:
        return version
    older = [item for item in available if version_key(item) < version_key(version)]
    if strict or not older:
        raise ValueError(f"No schema for {version}. Available: {', '.join(available)}")
    return max(older, key=version_key)


@dataclass(frozen=True)
class Selection:
    family: str
    version: str
    api: int | None
    schema: Path
    warnings: tuple[str, ...]


def select(
    service: str,
    package: str | None,
    api: int | None,
    *,
    strict: bool,
    warn_fallback: bool = True,
) -> Selection:
    info = catalog().get(service)
    if info is None:
        raise ValueError(f"Unknown service {service}. Run apinix list-services.")
    requested = info.package_version if package is None else package
    version = select_version(list(info.releases), requested, strict=strict)
    release = info.releases[version]
    chosen = release.default if api is None else api
    if chosen not in release.available:
        raise ValueError(
            f"No matching API for {service} {version}: {release.available}"
        )
    warnings = []
    if version != requested and warn_fallback:
        warnings.append(
            f"No schema for {service} {requested}. Using {version} (unverified)."
        )
    if chosen not in release.tested:
        warnings.append(f"Untested {service} API v{chosen}")
    filename = "schema.json" if chosen is None else f"v{chosen}.json"
    root = root_for(info.family)
    schema = root / "catalog" / service / version / filename
    return Selection(info.family, version, chosen, schema, tuple(warnings))
