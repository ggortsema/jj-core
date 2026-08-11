"""Root command-line composition for JJ core."""

from __future__ import annotations

import typer

from jj_core.plugins.commands import plugin_app
from jj_core.plugins.loader import register_enabled_plugins


def create_app() -> typer.Typer:
    """Build the root app after discovering this installation's enabled plugins."""
    app = typer.Typer(
        name="jj",
        help="Johnny-Johnny extensible engineering assistant core.",
        no_args_is_help=True,
    )
    app.add_typer(plugin_app, name="plugin")
    register_enabled_plugins(app)
    return app


def main() -> None:
    """Run the dynamically assembled JJ command line."""
    create_app()()
