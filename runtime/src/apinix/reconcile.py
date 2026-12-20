from typing import Protocol

type Settings = dict[str, object]


class Resource(Protocol):
    def read(self) -> Settings: ...
    def write(self, settings: Settings) -> None: ...


def differences(current: Settings, desired: Settings) -> list[str]:
    return sorted(name for name, value in desired.items() if current.get(name) != value)


def reconcile(resource: Resource, desired: Settings, *, preview: bool) -> list[str]:
    current = resource.read()
    changes = differences(current, desired)
    if preview or not changes:
        return changes

    # PUT replaces the resource, including settings outside our declaration.
    resource.write(current | desired)
    remaining = differences(resource.read(), desired)
    if remaining:
        raise ValueError(f"Settings differ after update: {', '.join(remaining)}")
    return changes
