"""Safe text retrieval for local files and declarative remote descriptors."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

DEFAULT_HTTP_TIMEOUT_SECONDS = 10.0


class LocationReadError(RuntimeError):
    """Raised when a catalog or descriptor cannot be retrieved."""


def is_http_url(value: str) -> bool:
    return urlparse(value).scheme in {"http", "https"}


def read_text_location(location: str) -> str:
    if is_http_url(location):
        request = Request(location, headers={"User-Agent": "jj-core/0.1"})
        try:
            with urlopen(request, timeout=DEFAULT_HTTP_TIMEOUT_SECONDS) as response:
                return response.read().decode("utf-8")
        except Exception as exc:  # urllib exposes several transport exception types
            raise LocationReadError(f"Unable to retrieve {location}: {exc}") from exc

    path = Path(location).expanduser()
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise LocationReadError(f"Unable to read {path}: {exc}") from exc
