"""Check installed adapters with only the dependencies of the selected CLI."""

import sys
from importlib.metadata import entry_points
from importlib.util import find_spec
from pathlib import Path


def check_catalog(families: list[str]) -> None:
    from apinix.catalog import catalog, select, version_key  # noqa: PLC0415

    services = catalog()
    assert {info.family for info in services.values()} == set(families)
    for name, info in services.items():
        newest = max(info.releases, key=version_key)
        assert info.package_version == newest
        if info.releases[newest].tested:
            assert select(name, None, None, strict=True).version == newest
        for version, release in info.releases.items():
            for api in release.available:
                choice = select(name, version, api, strict=True)
                assert choice.schema.is_file()


def check(commands: Path, component: str, families: list[str]) -> None:
    adapters = entry_points(group=f"apinix.{component}")
    assert sorted(entry.name for entry in adapters) == sorted(families)
    expected = {"apinix" if component == "runtime" else f"apinix-{component}"}
    for adapter in adapters:
        expected.update(
            script.name
            for script in entry_points(group="console_scripts")
            if script.module == adapter.module
            or script.module.startswith(f"{adapter.module}.")
        )
        module = adapter.load()
        if component == "runtime":
            assert callable(module.run)
        elif component == "discovery":
            assert callable(module.discover)
        else:
            assert callable(module.discover)
            assert callable(module.extract)

    assert {path.name for path in commands.iterdir()} == expected

    if component == "runtime":
        check_catalog(families)
    if component != "schema":
        for name in ("apinix_schema", "openapi_pydantic", "pydantic"):
            assert find_spec(name) is None, name
    if component != "runtime":
        assert find_spec("apinix") is None
    if component != "discovery":
        assert find_spec("apinix_discovery") is None


if __name__ == "__main__":
    check(Path(sys.argv[1]), sys.argv[2], sys.argv[3:])
