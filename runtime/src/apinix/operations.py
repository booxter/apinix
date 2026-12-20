import re
from dataclasses import dataclass
from urllib.parse import quote

import httpx

from .reconcile import Settings
from .records import mapping


def api_path(definition: Settings, name: str, key: str = "path") -> str:
    path = definition.get(key)
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
        raise ValueError(f"{name}: expected an API path relative to the endpoint")
    return path


def bindings(value: object) -> dict[str, str]:
    result = {}
    for name, field in mapping(value, "bindings").items():
        if not isinstance(field, str):
            raise TypeError(f"{name}: expected a field name")
        result[name] = field
    return result


@dataclass(frozen=True)
class Write:
    method: str
    path: str
    query: dict[str, str]
    constants: dict[str, str]
    project: dict[str, str] | None
    body: str | None

    @classmethod
    def load(cls, value: object) -> "Write":
        spec = mapping(value, "write")
        method = spec.get("method")
        if method not in ("POST", "PUT"):
            raise ValueError("Expected a POST or PUT operation")
        body = spec.get("body")
        if body is not None and not isinstance(body, str):
            raise TypeError("Expected a body field")
        return cls(
            method,
            api_path(spec, "write"),
            bindings(spec.get("query", {})),
            bindings(spec.get("constants", {})),
            bindings(spec["project"]) if "project" in spec else None,
            body,
        )

    def settings_id(self, row: Settings) -> int | None:
        """Singleton updates can bind a numeric route parameter from the GET."""
        parameter = re.search(r"\{(\w+)\}", self.path)
        if not parameter:
            return None
        identifier = row.get(parameter[1])
        if type(identifier) is not int:
            raise ValueError(f"Expected a numeric ID in {parameter[1]}")
        return identifier

    def send(
        self, client: httpx.Client, row: Settings, identifier: int | str | None = None
    ) -> httpx.Response:
        path = self.path
        if "{" in path:
            if identifier is None or identifier in ("", ".", ".."):
                raise ValueError(f"{path}: missing or invalid identifier")
            path = re.sub(r"\{\w+\}", quote(str(identifier), safe=""), path)
        params = self.constants | {
            name: str(row[field]) for name, field in self.query.items()
        }
        payload: object = row
        if self.body:
            payload = row[self.body]
        elif self.project is not None:
            payload = (
                {name: row[field] for name, field in self.project.items()}
                if self.project
                else None
            )
        return client.request(
            self.method, path, params=params, json=payload
        ).raise_for_status()
