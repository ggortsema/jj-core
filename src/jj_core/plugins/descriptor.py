"""Convention-based plugin metadata parsing and install-reference resolution."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version as distribution_version
from pathlib import Path
import re
import tomllib

from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.utils import canonicalize_name
from packaging.version import InvalidVersion, Version

from jj_core import __version__
from jj_core.plugins.catalog import PluginCatalog
from jj_core.plugins.descriptor_constants import (
    DESCRIPTOR_FILENAME,
    DESCRIPTOR_SCHEMA_VERSION,
)
from jj_core.plugins.models import PluginState, ResolvedPlugin
from jj_core.plugins.repository import (
    PluginRepositoryError,
    checkout_repository,
    is_repository_reference,
)

_IDENTIFIER_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class PluginDescriptorError(RuntimeError):
    """Raised when a plugin reference or descriptor is invalid."""


class PluginResolver:
    def __init__(self, catalog: PluginCatalog | None = None) -> None:
        self.catalog = catalog or PluginCatalog.load()

    def resolve(self, reference: str) -> ResolvedPlugin:
        reference = reference.strip()
        if not reference:
            raise PluginDescriptorError(
                "A catalog plugin name, local project directory, or Git repository "
                "URL is required."
            )

        local_path = Path(reference).expanduser()
        if local_path.exists():
            project = (
                local_path.resolve()
                if local_path.is_dir()
                else local_path.resolve().parent
            )
            descriptor = (
                project / DESCRIPTOR_FILENAME
                if local_path.is_dir()
                else local_path.resolve()
            )
            return self._resolve_project(
                project,
                descriptor,
                source=str(project),
                editable=True,
                descriptor_location=str(descriptor),
            )

        requested_name: str | None = None
        if is_repository_reference(reference):
            repository = reference
        else:
            requested_name = reference
            repository = self.catalog.repository_for(reference)

        try:
            with checkout_repository(repository) as checkout:
                resolved = self._resolve_project(
                    checkout.checkout_path,
                    checkout.descriptor_path,
                    source=checkout.install_source,
                    editable=False,
                    descriptor_location=(
                        f"{repository.rstrip('/')}/{DESCRIPTOR_FILENAME}"
                    ),
                )
        except PluginRepositoryError as exc:
            raise PluginDescriptorError(str(exc)) from exc

        if requested_name is not None and resolved.state.name != requested_name:
            raise PluginDescriptorError(
                f"Catalog entry '{requested_name}' resolved repository for "
                f"plugin '{resolved.state.name}'."
            )
        return resolved

    def _resolve_project(
        self,
        project: Path,
        descriptor: Path,
        *,
        source: str,
        editable: bool,
        descriptor_location: str,
    ) -> ResolvedPlugin:
        payload = _load_descriptor(descriptor)
        state = _state_from_descriptor(payload, source=source, editable=editable)
        _validate_core_compatibility(payload, state.name)
        _validate_project_metadata(project, state)
        return ResolvedPlugin(
            state=state,
            descriptor_location=descriptor_location,
        )


def _load_descriptor(path: Path) -> dict[str, object]:
    if not path.is_file():
        raise PluginDescriptorError(
            f"Plugin project does not contain {DESCRIPTOR_FILENAME} at its root: "
            f"{path.parent}"
        )
    try:
        payload = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise PluginDescriptorError(f"Invalid plugin descriptor at {path}: {exc}") from exc
    if payload.get("schema_version") != DESCRIPTOR_SCHEMA_VERSION:
        raise PluginDescriptorError(
            f"Unsupported descriptor schema {payload.get('schema_version')!r} at "
            f"{path}; expected {DESCRIPTOR_SCHEMA_VERSION}."
        )
    return payload


def _state_from_descriptor(
    payload: dict[str, object],
    *,
    source: str,
    editable: bool,
) -> PluginState:
    raw_plugin = payload.get("plugin")
    if not isinstance(raw_plugin, dict):
        raise PluginDescriptorError("Plugin descriptor requires a [plugin] table.")

    name = _required_string(raw_plugin, "name")
    distribution = _required_string(raw_plugin, "distribution")
    plugin_version = _required_string(raw_plugin, "version")
    namespace = _required_string(raw_plugin, "namespace")
    description = _required_string(raw_plugin, "description")

    _validate_identifier("plugin name", name)
    _validate_identifier("plugin namespace", namespace)
    try:
        Version(plugin_version)
    except InvalidVersion as exc:
        raise PluginDescriptorError(
            f"Plugin '{name}' has invalid version '{plugin_version}'."
        ) from exc

    return PluginState(
        name=name,
        distribution=distribution,
        version=plugin_version,
        namespace=namespace,
        description=description,
        source=source,
        editable=editable,
        enabled=True,
    )


def _validate_project_metadata(project: Path, state: PluginState) -> None:
    pyproject = project / "pyproject.toml"
    if not pyproject.is_file():
        raise PluginDescriptorError(
            f"Plugin project '{project}' does not contain pyproject.toml."
        )
    try:
        payload = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise PluginDescriptorError(f"Invalid plugin pyproject.toml at {project}: {exc}") from exc

    raw_project = payload.get("project")
    if not isinstance(raw_project, dict):
        raise PluginDescriptorError("Plugin pyproject.toml requires a [project] table.")

    project_name = raw_project.get("name")
    if not isinstance(project_name, str) or canonicalize_name(project_name) != canonicalize_name(
        state.distribution
    ):
        raise PluginDescriptorError(
            f"Plugin '{state.name}' descriptor distribution '{state.distribution}' "
            f"does not match pyproject name {project_name!r}."
        )

    project_version = raw_project.get("version")
    try:
        versions_match = (
            isinstance(project_version, str)
            and Version(project_version) == Version(state.version)
        )
    except InvalidVersion:
        versions_match = False
    if not versions_match:
        raise PluginDescriptorError(
            f"Plugin '{state.name}' descriptor version '{state.version}' does not "
            f"match pyproject version {project_version!r}."
        )

    raw_entry_points = raw_project.get("entry-points")
    plugin_group = (
        raw_entry_points.get("jj.plugins")
        if isinstance(raw_entry_points, dict)
        else None
    )
    target = plugin_group.get(state.name) if isinstance(plugin_group, dict) else None
    if not isinstance(target, str) or not target.strip():
        raise PluginDescriptorError(
            f"Plugin '{state.name}' must declare an entry point named "
            f"'{state.name}' in [project.entry-points.\"jj.plugins\"]."
        )


def _validate_core_compatibility(payload: dict[str, object], plugin_name: str) -> None:
    raw = payload.get("compatibility", {})
    if not isinstance(raw, dict):
        raise PluginDescriptorError("The [compatibility] value must be a table.")
    specifier_text = raw.get("jj_core")
    if specifier_text is None:
        return
    if not isinstance(specifier_text, str) or not specifier_text.strip():
        raise PluginDescriptorError("compatibility.jj_core must be a version specifier.")
    try:
        specifier = SpecifierSet(specifier_text)
        try:
            current_text = distribution_version("jj-core")
        except PackageNotFoundError:
            current_text = __version__
        current = Version(current_text)
    except (InvalidSpecifier, InvalidVersion) as exc:
        raise PluginDescriptorError(
            f"Plugin '{plugin_name}' has invalid JJ compatibility metadata."
        ) from exc
    if current not in specifier:
        raise PluginDescriptorError(
            f"Plugin '{plugin_name}' requires jj-core {specifier_text}; "
            f"this installation is {current}."
        )


def _required_string(raw: dict[str, object], key: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value.strip():
        raise PluginDescriptorError(f"Plugin descriptor requires non-empty '{key}'.")
    return value.strip()


def _validate_identifier(label: str, value: str) -> None:
    if not _IDENTIFIER_PATTERN.fullmatch(value):
        raise PluginDescriptorError(
            f"Invalid {label} '{value}'. Use lowercase words separated by hyphens."
        )
