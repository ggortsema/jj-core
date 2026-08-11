"""Composition of enabled plugin namespaces into the root CLI."""

from __future__ import annotations

import typer

from jj_core.plugin_api import validate_cli_plugin
from jj_core.plugins.config import PluginConfigError, PluginConfigStore
from jj_core.plugins.discovery import discover_plugin_entry_points

CORE_NAMESPACES = {"plugin"}


def register_enabled_plugins(root_app: typer.Typer) -> None:
    """Load configured plugins without making optional failures fatal to JJ core."""
    try:
        configured = PluginConfigStore().load()
    except PluginConfigError as exc:
        _warn(str(exc))
        return

    discovered = discover_plugin_entry_points()
    claimed_namespaces = set(CORE_NAMESPACES)

    for name, state in sorted(configured.items()):
        if not state.enabled:
            continue

        candidates = discovered.get(name, [])
        if not candidates:
            _warn(
                f"Plugin '{name}' is configured but not installed in the JJ runtime."
            )
            continue
        if len(candidates) > 1:
            _warn(
                f"Plugin '{name}' has {len(candidates)} installed entry points; "
                "JJ requires exactly one."
            )
            continue

        try:
            plugin = validate_cli_plugin(candidates[0].load(), expected_name=name)
            if plugin.namespace != state.namespace:
                raise ValueError(
                    f"Configured namespace '{state.namespace}' does not match "
                    f"plugin namespace '{plugin.namespace}'."
                )
            if plugin.namespace in claimed_namespaces:
                raise ValueError(
                    f"Namespace '{plugin.namespace}' is already registered."
                )
            root_app.add_typer(
                plugin.app,
                name=plugin.namespace,
                help=plugin.description,
            )
            claimed_namespaces.add(plugin.namespace)
        except Exception as exc:
            _warn(f"Plugin '{name}' could not be loaded: {exc}")


def _warn(message: str) -> None:
    typer.echo(f"Warning: {message}", err=True)
