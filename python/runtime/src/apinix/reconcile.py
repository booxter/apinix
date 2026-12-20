from collections.abc import Callable
from dataclasses import dataclass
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


@dataclass
class SettingsPlan:
    resource: Resource
    desired: Settings
    current: Settings
    fields: Settings
    prepare: Callable[[Settings, Settings], Settings] | None
    partial: bool

    @property
    def changes(self) -> list[str]:
        return differences(self.current, self.fields)

    def apply(self) -> None:
        if not self.changes:
            return
        if self.partial:
            self.resource.write({key: self.fields[key] for key in self.changes})
        else:
            self.resource.write(overlay(self.current, self.fields))
        # Recalculate against server defaults for newly created list entries.
        actual = self.resource.read()
        expected = self.prepare(actual, self.desired) if self.prepare else self.desired
        remaining = differences(actual, expected)
        if remaining:
            raise ValueError(f"Settings differ after update: {', '.join(remaining)}")


def plan_settings(
    resource: Resource,
    desired: Settings,
    prepare: Callable[[Settings, Settings], Settings] | None = None,
    *,
    partial: bool = False,
) -> SettingsPlan:
    current = resource.read()
    fields = prepare(current, desired) if prepare else desired
    return SettingsPlan(resource, desired, current, fields, prepare, partial)
