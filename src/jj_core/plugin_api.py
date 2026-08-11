"""Public API implemented by JJ CLI plugins."""

from __future__ import annotations

from dataclasses import dataclass
import re

import typer

PLUGIN_ENTRY_POINT_GROUP = "jj.plugins"
_PLUGIN_NAME_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@dataclass(frozen=True, slots=True)
class CliPlugin:
    """A plugin-owned Typer namespace contributed to the root JJ CLI."""

    name: str
    namespace: str
    description: str
    app: typer.Typer


def validate_cli_plugin(plugin: object, *, expected_name: str | None = None) -> CliPlugin:
    """Validate an object loaded from the ``jj.plugins`` entry-point group."""
    if not isinstance(plugin, CliPlugin):
        raise TypeError(
            "JJ plugin entry points must resolve to jj_core.plugin_api.CliPlugin objects."
        )

    _validate_identifier("plugin name", plugin.name)
    _validate_identifier("plugin namespace", plugin.namespace)

    if expected_name is not None and plugin.name != expected_name:
        raise ValueError(
            f"Entry point '{expected_name}' loaded plugin '{plugin.name}'. "
            "The names must match."
        )
    if not plugin.description.strip():
        raise ValueError(f"Plugin '{plugin.name}' must have a non-empty description.")
    return plugin


def _validate_identifier(label: str, value: str) -> None:
    if not _PLUGIN_NAME_PATTERN.fullmatch(value):
        raise ValueError(
            f"Invalid {label} '{value}'. Use lowercase words separated by hyphens."
        )
