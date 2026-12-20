import re
from dataclasses import dataclass
from urllib.parse import quote

import httpx

from apinix_core.contract import IdentifierType
from apinix_core.contract import Write as WriteSpec

from .reconcile import Settings
from .records import mapping


def checked_identifier(
    value: object, kind: IdentifierType | None, name: str
) -> int | str:
    if type(value) is int and kind != "string":
        return value
    if isinstance(value, str) and kind != "integer" and value not in ("", ".", ".."):
        return value
    raise ValueError(f"{name}: expected {kind or 'integer or string'} identifier")


def bind_path(path: str, identifier: int | str | None) -> str:
    if identifier is None or identifier in ("", ".", ".."):
        raise ValueError(f"{path}: missing or invalid identifier")
    return re.sub(r"\{\w+\}", quote(str(identifier), safe=""), path)


def bindings(value: object) -> dict[str, str]:
    result = {}
    for name, field in mapping(value, "bindings").items():
        if not isinstance(field, str):
            raise TypeError(f"{name}: expected a field name")
        result[name] = field
    return result


@dataclass(frozen=True)
class Write:
    spec: WriteSpec

    def settings_id(
        self, row: Settings, kind: IdentifierType | None
    ) -> int | str | None:
        """Singleton updates can bind a route parameter from the GET."""
        parameter = re.search(r"\{(\w+)\}", self.spec["path"])
        if not parameter:
            return None
        return checked_identifier(row.get(parameter[1]), kind, parameter[1])

    def send(
        self, client: httpx.Client, row: Settings, identifier: int | str | None = None
    ) -> httpx.Response:
        path = self.spec["path"]
        if "{" in path:
            path = bind_path(path, identifier)
        params = self.spec.get("constants", {}) | {
            name: str(row[field]) for name, field in self.spec.get("query", {}).items()
        }
        payload: object = row
        if "omit" in self.spec:
            payload = {
                key: value for key, value in row.items() if key not in self.spec["omit"]
            }
        elif "body" in self.spec:
            payload = row[self.spec["body"]]
        elif "project" in self.spec:
            project = self.spec["project"]
            payload = (
                {name: row[field] for name, field in project.items()}
                if project
                else None
            )
        return client.request(
            self.spec["method"], path, params=params, json=payload
        ).raise_for_status()
