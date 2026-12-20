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


def reconcile(resource: Resource, desired: Settings, *, preview: bool) -> list[str]:
    current = resource.read()
    changes = differences(current, desired)
    if preview or not changes:
        return changes

    # PUT replaces the resource, including settings outside our declaration.
    resource.write(overlay(current, desired))
    remaining = differences(resource.read(), desired)
    if remaining:
        raise ValueError(f"Settings differ after update: {', '.join(remaining)}")
    return changes
