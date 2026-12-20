from collections.abc import Callable
from typing import Protocol

type Settings = dict[str, object]


class Resource(Protocol):
    def read(self) -> Settings: ...
    def write(self, settings: Settings) -> None: ...


def overlay(current: Settings, desired: Settings) -> Settings:
    """Preserve omitted object properties. Lists declare their full membership."""
    result = current.copy()
    for name, value in desired.items():
        previous = current.get(name)
        if isinstance(previous, dict) and isinstance(value, dict):
            result[name] = overlay(previous, value)
        else:
            result[name] = value
    return result


def differences(current: Settings, desired: Settings) -> list[str]:
    return sorted(
        name
        for name, value in overlay(current, desired).items()
        if current.get(name) != value
    )


def reconcile(
    resource: Resource,
    desired: Settings,
    *,
    preview: bool,
    prepare: Callable[[Settings, Settings], Settings] | None = None,
) -> list[str]:
    current = resource.read()
    fields = prepare(current, desired) if prepare else desired
    changes = differences(current, fields)
    if preview or not changes:
        return changes

    resource.write(overlay(current, fields))
    # Recalculate against the server's defaults for newly created list entries.
    actual = resource.read()
    expected = prepare(actual, desired) if prepare else desired
    remaining = differences(actual, expected)
    if remaining:
        raise ValueError(f"Settings differ after update: {', '.join(remaining)}")
    return changes
