"""Check installed adapters with only the dependencies of the selected CLI."""

import sys
from importlib.metadata import entry_points
from importlib.util import find_spec


def check(component: str, families: list[str]) -> None:
    adapters = entry_points(group=f"apinix.{component}")
    assert sorted(entry.name for entry in adapters) == sorted(families)
    for adapter in adapters:
        module = adapter.load()
        if component == "runtime":
            assert callable(module.run)
        elif component == "discovery":
            assert callable(module.discover)
        else:
            assert callable(module.discover)
            assert callable(module.extract)

    if component != "schema":
        for name in ("apinix_schema", "openapi_pydantic", "pydantic"):
            assert find_spec(name) is None, name
    if component != "runtime":
        assert find_spec("apinix") is None
    if component != "discovery":
        assert find_spec("apinix_discovery") is None


if __name__ == "__main__":
    check(sys.argv[1], sys.argv[2:])
