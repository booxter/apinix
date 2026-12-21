from collections.abc import Callable
from time import sleep

import httpx


def connect(url: str, headers: dict[str, str]) -> httpx.Client:
    endpoint = httpx.URL(url)
    if not endpoint.host or endpoint.userinfo or endpoint.query or endpoint.fragment:
        raise ValueError("Expected a server URL without credentials, query or fragment")
    if endpoint.scheme != "https" and (
        endpoint.scheme != "http"
        or endpoint.host
        not in {
            "127.0.0.1",
            "::1",
            "localhost",
        }
    ):
        raise ValueError("Plain HTTP requires a loopback endpoint")

    return httpx.Client(
        base_url=endpoint,
        headers=headers,
        transport=httpx.HTTPTransport(retries=7),
        timeout=30,
    )


class MissingResourceError(ValueError):
    """A required existing entry may still be initializing."""


def retry_read[T](read: Callable[[], T]) -> T:
    # An API can accept requests before it has populated its collections.
    # Only retry reads and planning, never replay an ambiguous write.
    for delay in (0.25, 0.5, 1, 2, 4, 8, 16):
        try:
            return read()
        except httpx.HTTPStatusError as error:
            if (
                error.request.method != "GET"
                or error.response.status_code != httpx.codes.SERVICE_UNAVAILABLE
            ):
                raise
        except MissingResourceError:
            pass
        sleep(delay)
    return read()
