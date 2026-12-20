from dataclasses import dataclass

import httpx

from ..client import retry_read
from ..reconcile import Settings
from ..records import mapping, rows


@dataclass
class SettingsResource:
    client: httpx.Client
    path: str

    def read(self) -> Settings:
        response = retry_read(lambda: self.client.get(self.path).raise_for_status())
        settings = response.json()
        if not isinstance(settings, dict) or type(settings.get("id")) is not int:
            raise ValueError("Expected a settings object with a numeric ID")
        return settings

    def write(self, settings: Settings) -> None:
        response = self.client.put(f"{self.path}/{settings['id']}", json=settings)
        response.raise_for_status()


def read_collection(client: httpx.Client, path: str) -> list[Settings]:
    data = client.get(path).raise_for_status().json()
    if isinstance(data, list):
        return rows(data, path)

    # A partial list could turn an update into a duplicate creation.
    result: list[Settings] = []
    page = 1
    while True:
        payload = mapping(data, path)
        records = rows(payload.get("records"), path)
        total = payload.get("totalRecords")
        if payload.get("page") != page or not isinstance(total, int):
            raise ValueError(f"{path}: invalid pagination")
        result.extend(records)
        if len(result) == total:
            return result
        if not records or len(result) > total:
            raise ValueError(f"{path}: inconsistent page size")
        page += 1
        data = client.get(path, params={"page": page}).raise_for_status().json()
