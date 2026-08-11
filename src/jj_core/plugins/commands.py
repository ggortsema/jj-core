"""Core-owned CLI commands for managing optional JJ plugins."""

from __future__ import annotations

from typing import Annotated

from rich.console import Console
from rich.table import Table
import typer

from jj_core.plugins.catalog import PluginCatalog, PluginCatalogError
from jj_core.plugins.config import PluginConfigError, default_config_path
from jj_core.plugins.descriptor import PluginDescriptorError
from jj_core.plugins.manager import PluginManagementError, PluginManager
from jj_core.plugins.runtime import RuntimeReconciliationError

plugin_app = typer.Typer(
    help="Install, inspect, and remove JJ plugins.",
    no_args_is_help=True,
)
console = Console()


@plugin_app.command("install")
def install_plugin(
    reference: Annotated[
        str,
        typer.Argument(
            help=(
                "Known plugin name, local plugin directory, or Git repository URL."
            )
        ),
    ],
) -> None:
    """Install and enable a plugin in the uv-managed JJ runtime."""
    try:
        state = PluginManager().install(reference)
    except _EXPECTED_ERRORS as exc:
        _fail(str(exc))

    typer.echo(f"Installed and enabled plugin '{state.name}'.")
    typer.echo(f"Namespace: jj {state.namespace}")
    typer.echo(f"Configuration: {default_config_path()}")
    typer.echo(f"Run 'jj {state.namespace} --help' to inspect its commands.")


@plugin_app.command("remove")
def remove_plugin(
    name: Annotated[str, typer.Argument(help="Configured plugin name.")],
) -> None:
    """Remove a plugin from desired state and rebuild the JJ runtime."""
    try:
        removed = PluginManager().remove(name)
    except _EXPECTED_ERRORS as exc:
        _fail(str(exc))

    typer.echo(f"Removed plugin '{removed.name}'.")


@plugin_app.command("list")
def list_plugins() -> None:
    """Show configured plugins and whether their entry points are installed."""
    try:
        manager = PluginManager()
        configured = manager.configured()
        installed_names = manager.installed_entry_point_names()
    except _EXPECTED_ERRORS as exc:
        _fail(str(exc))

    if not configured:
        typer.echo("No plugins configured.")
        typer.echo(f"Configuration: {default_config_path()}")
        return

    table = Table(title="JJ Plugins")
    table.add_column("Plugin")
    table.add_column("Namespace")
    table.add_column("Version")
    table.add_column("Installed")
    table.add_column("Enabled")
    table.add_column("Source", overflow="fold")
    for name, state in sorted(configured.items()):
        table.add_row(
            name,
            state.namespace,
            state.version,
            "yes" if name in installed_names else "no",
            "yes" if state.enabled else "no",
            state.source,
        )
    console.print(table)
    typer.echo(f"Configuration: {default_config_path()}")


@plugin_app.command("catalog")
def list_catalog() -> None:
    """List friendly plugin names and their configured repositories."""
    try:
        entries = PluginCatalog.load().entries()
    except PluginCatalogError as exc:
        _fail(str(exc))
    if not entries:
        typer.echo("The configured plugin catalog is empty.")
        return

    table = Table(title="JJ Plugin Catalog")
    table.add_column("Plugin")
    table.add_column("Repository", overflow="fold")
    for name, repository in entries:
        table.add_row(name, repository)
    console.print(table)


_EXPECTED_ERRORS = (
    PluginCatalogError,
    PluginConfigError,
    PluginDescriptorError,
    PluginManagementError,
    RuntimeReconciliationError,
)


def _fail(message: str) -> None:
    typer.echo(f"Error: {message}", err=True)
    raise typer.Exit(code=1)
