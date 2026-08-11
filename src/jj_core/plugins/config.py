"""Persistent desired state for the local JJ plugin installation."""

from __future__ import annotations

from dataclasses import asdict
import os
from pathlib import Path
import tempfile
import tomllib
import json

from jj_core.plugins.models import PluginState

CONFIG_SCHEMA_VERSION = 1
CONFIG_FILENAME = "plugins.toml"


class PluginConfigError(RuntimeError):
    """Raised when the local plugin configuration is invalid."""


class PluginConfigStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_config_path()

    def load(self) -> dict[str, PluginState]:
        if not self.path.exists():
            return {}

        try:
            payload = tomllib.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as exc:
            raise PluginConfigError(
                f"Unable to read JJ plugin configuration at {self.path}: {exc}"
            ) from exc

        schema_version = payload.get("schema_version")
        if schema_version != CONFIG_SCHEMA_VERSION:
            raise PluginConfigError(
                f"Unsupported plugin configuration schema {schema_version!r}; "
                f"expected {CONFIG_SCHEMA_VERSION}."
            )

        raw_plugins = payload.get("plugins", {})
        if not isinstance(raw_plugins, dict):
            raise PluginConfigError("The 'plugins' configuration value must be a table.")

        plugins: dict[str, PluginState] = {}
        for name, raw in raw_plugins.items():
            if not isinstance(raw, dict):
                raise PluginConfigError(f"Configuration for plugin '{name}' must be a table.")
            try:
                state = PluginState(
                    name=name,
                    distribution=_required_string(raw, "distribution", name),
                    version=_required_string(raw, "version", name),
                    namespace=_required_string(raw, "namespace", name),
                    description=_required_string(raw, "description", name),
                    source=_required_string(raw, "source", name),
                    editable=_required_bool(raw, "editable", name),
                    enabled=_optional_bool(raw, "enabled", name, default=True),
                )
            except PluginConfigError:
                raise
            plugins[name] = state
        return plugins

    def save(self, plugins: dict[str, PluginState]) -> None:
        rendered = _render_plugins_toml(plugins)
        self.path.parent.mkdir(parents=True, exist_ok=True)

        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=f".{self.path.name}.",
                delete=False,
            ) as temporary:
                temporary.write(rendered)
                temporary.flush()
                os.fsync(temporary.fileno())
                temporary_path = Path(temporary.name)
            temporary_path.chmod(0o600)
            os.replace(temporary_path, self.path)
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()


def default_config_path() -> Path:
    explicit = os.environ.get("JJ_CONFIG_HOME")
    if explicit:
        return Path(explicit).expanduser().resolve() / CONFIG_FILENAME

    xdg_config_home = os.environ.get("XDG_CONFIG_HOME")
    if xdg_config_home:
        return Path(xdg_config_home).expanduser().resolve() / "jj" / CONFIG_FILENAME

    return Path.home() / ".config" / "jj" / CONFIG_FILENAME


def _required_string(raw: dict[str, object], key: str, plugin_name: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value.strip():
        raise PluginConfigError(
            f"Plugin '{plugin_name}' requires a non-empty string value for '{key}'."
        )
    return value.strip()


def _required_bool(raw: dict[str, object], key: str, plugin_name: str) -> bool:
    value = raw.get(key)
    if not isinstance(value, bool):
        raise PluginConfigError(f"Plugin '{plugin_name}' requires a boolean '{key}'.")
    return value


def _optional_bool(
    raw: dict[str, object], key: str, plugin_name: str, *, default: bool
) -> bool:
    if key not in raw:
        return default
    return _required_bool(raw, key, plugin_name)


def _render_plugins_toml(plugins: dict[str, PluginState]) -> str:
    lines = [f"schema_version = {CONFIG_SCHEMA_VERSION}", ""]
    for name, state in sorted(plugins.items()):
        lines.append(f"[plugins.{json.dumps(name, ensure_ascii=False)}]")
        values = asdict(state)
        for key in (
            "distribution",
            "version",
            "namespace",
            "description",
            "source",
        ):
            lines.append(f"{key} = {json.dumps(values[key], ensure_ascii=False)}")
        lines.append(f"editable = {str(state.editable).lower()}")
        lines.append(f"enabled = {str(state.enabled).lower()}")
        lines.append("")
    return "\n".join(lines)
