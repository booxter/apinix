from collections.abc import Callable
from dataclasses import dataclass
from time import sleep

import httpx

from .reconcile import Settings


class MissingResource(ValueError):
    """A required existing entry may still be initializing."""


def retry_read[T](read: Callable[[], T]) -> T:
    # An API can accept requests before it has populated its collections.
    # Only retry reads and planning, never replay an ambiguous write.
    for delay in (0.25, 0.5, 1, 2, 4):
        try:
            return read()
        except httpx.HTTPStatusError as error:
            if error.request.method != "GET" or error.response.status_code != 503:
                raise
        except MissingResource:
            pass
        sleep(delay)
    return read()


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
