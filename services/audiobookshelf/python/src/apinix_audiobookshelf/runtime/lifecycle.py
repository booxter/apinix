import base64
import json
import re
from pathlib import Path
from typing import override

import httpx

from apinix.collections import Catalog, Deferral
from apinix.credentials import write_private
from apinix.manifest import validate
from apinix.reconcile import Settings, differences
from apinix.records import mapping
from apinix.resources import HttpCollection, read_collection


def key_id(token: str) -> object:
    # Compare the ID only to prevent self-revocation. The server authenticates.
    _, payload, _ = token.split(".")
    decoded = base64.urlsafe_b64decode(payload + "===")
    return mapping(json.loads(decoded), "token").get("keyId")


class ApiKeys(HttpCollection):
    @override
    def deferral(self, key: str, catalog: Catalog) -> Deferral | None:
        name = self.model.entries[key].get("userName")
        if isinstance(name, str):
            return catalog.resources["users"].deferral(name, catalog)
        return None

    def destination(self, key: str) -> Path:
        if not self.credentials or not self.credentials.path:
            raise ValueError("Key issuance requires a private state directory")
        if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", key):
            raise ValueError("Use a simple filename for an issued key")
        if self.model.private:
            key = self.credentials.private_name(key)
        return self.credentials.path.parent / "keys" / key

    def protect_active(self, row: Settings) -> None:
        token = self.client.headers["Authorization"].removeprefix("Bearer ")
        if key_id(token) == self.identifier(row):
            raise ValueError("Cannot change the key used by Apinix")

    @override
    def fields(self, key: str, current: Settings | None, desired: Settings) -> Settings:
        fields = super().fields(key, current, desired)
        if fields.pop("issue", False):
            path = self.destination(key)
            if current:
                if not path.is_file() or key_id(path.read_text()) != self.identifier(
                    current
                ):
                    raise ValueError(f"{key}: restore the saved key or use a new name")
            elif path.exists():
                raise ValueError(f"{key}: refusing to overwrite a saved credential")
        elif current is None:
            raise ValueError(f"{key}: enable issue to create an API key")
        return fields

    @override
    def finish_insert(self, row: Settings, response: httpx.Response) -> None:
        record = response.json()["apiKey"]
        token = record["apiKey"]
        if not isinstance(token, str) or key_id(token) != self.identifier(record):
            raise ValueError("Invalid API key response")
        path = self.destination(str(row["name"]))
        path.parent.mkdir(mode=0o700, exist_ok=True)
        write_private(path, token)

    @override
    def write(self, current: Settings | None, fields: Settings) -> None:
        if current:
            self.protect_active(current)
        super().write(current, fields)

    @override
    def remove(self, row: Settings) -> None:
        self.protect_active(row)
        super().remove(row)


class Providers(HttpCollection):
    def check_unused(self, row: Settings) -> None:
        slug = f"custom-{self.identifier(row)}"
        libraries = read_collection(self.client, "/api/libraries", "libraries")
        if any(item.get("provider") == slug for item in libraries):
            raise ValueError("Move libraries off this provider before removing it")

    @override
    def fields(self, key: str, current: Settings | None, desired: Settings) -> Settings:
        fields = super().fields(key, current, desired)
        replace = fields.pop("replace", False)
        if current and differences(current, fields):
            if not replace:
                raise ValueError(f"{key}: provider changes require replace")
            validate(self.model.spec["settings"]["onCreate"], desired, key)
            self.check_unused(current)
        return fields

    @override
    def remove(self, row: Settings) -> None:
        self.check_unused(row)
        super().remove(row)

    @override
    def write(self, current: Settings | None, fields: Settings) -> None:
        if current:
            fields = {"name": current["name"], **fields}
            if "authHeaderValue" not in fields and current.get("authHeaderValue"):
                fields["authHeaderValue"] = current["authHeaderValue"]
        super().write(None, fields)
        if current:
            self.remove(current)
