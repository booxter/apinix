from dataclasses import dataclass

import httpx

from .reconcile import Settings


@dataclass
class SettingsResource:
    client: httpx.Client
    path: str

    def read(self) -> Settings:
        response = self.client.get(self.path)
        response.raise_for_status()
        settings = response.json()
        if not isinstance(settings, dict) or type(settings.get("id")) is not int:
            raise ValueError("Expected a settings object with a numeric ID")
        return settings

    def write(self, settings: Settings) -> None:
        response = self.client.put(f"{self.path}/{settings['id']}", json=settings)
        response.raise_for_status()
