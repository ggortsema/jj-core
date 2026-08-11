"""Resolution of known plugin names to Git repositories."""

from __future__ import annotations

from importlib.resources import files
import os
from pathlib import Path
import tomllib
from urllib.parse import urljoin, urlparse

from jj_core.plugins.io import LocationReadError, is_http_url, read_text_location
from jj_core.plugins.repository import is_repository_reference

CATALOG_SCHEMA_VERSION = 1


class PluginCatalogError(RuntimeError):
    """Raised when the built-in or configured plugin catalog is invalid."""


class PluginCatalog:
    def __init__(self, entries: dict[str, str]) -> None:
        self._entries = entries

    @classmethod
    def load(cls, location: str | None = None) -> "PluginCatalog":
        configured_location = location or os.environ.get("JJ_PLUGIN_CATALOG")
        if configured_location:
            try:
                text = read_text_location(configured_location)
            except LocationReadError as exc:
                raise PluginCatalogError(str(exc)) from exc
            base = configured_location
        else:
            resource = files("jj_core.plugins").joinpath("catalog.toml")
            text = resource.read_text(encoding="utf-8")
            base = ""

        try:
            payload = tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            raise PluginCatalogError(f"Invalid JJ plugin catalog: {exc}") from exc

        if payload.get("schema_version") != CATALOG_SCHEMA_VERSION:
            raise PluginCatalogError(
                f"Unsupported catalog schema {payload.get('schema_version')!r}; "
                f"expected {CATALOG_SCHEMA_VERSION}."
            )

        raw_plugins = payload.get("plugins", {})
        if not isinstance(raw_plugins, dict):
            raise PluginCatalogError("The catalog 'plugins' value must be a table.")

        entries: dict[str, str] = {}
        for name, raw in raw_plugins.items():
            if not isinstance(raw, dict):
                raise PluginCatalogError(f"Catalog entry '{name}' must be a table.")
            repository = raw.get("repository")
            if not isinstance(repository, str) or not repository.strip():
                raise PluginCatalogError(
                    f"Catalog entry '{name}' requires a repository location."
                )
            resolved = _resolve_relative_location(base, repository.strip())
            if not is_repository_reference(resolved) and not Path(resolved).exists():
                raise PluginCatalogError(
                    f"Catalog entry '{name}' does not identify a Git repository: "
                    f"{repository}"
                )
            entries[name] = resolved
        return cls(entries)

    def repository_for(self, name: str) -> str:
        try:
            return self._entries[name]
        except KeyError as exc:
            raise PluginCatalogError(
                f"Unknown plugin '{name}'. Use a local plugin directory, a Git "
                "repository URL, or a name present in the JJ plugin catalog."
            ) from exc

    def entries(self) -> tuple[tuple[str, str], ...]:
        return tuple(sorted(self._entries.items()))

    def names(self) -> tuple[str, ...]:
        return tuple(name for name, _ in self.entries())


def _resolve_relative_location(base: str, child: str) -> str:
    if is_repository_reference(child) or Path(child).expanduser().is_absolute() or not base:
        return child
    if is_http_url(base):
        return urljoin(base, child)
    parsed = urlparse(base)
    if parsed.scheme == "file":
        base_path = Path(parsed.path)
        return str((base_path.resolve().parent / child).resolve())
    return str((Path(base).expanduser().resolve().parent / child).resolve())
