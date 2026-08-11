"""Fresh-process verification used after uv reconstructs the JJ runtime."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version as distribution_version
import sys

from packaging.utils import canonicalize_name
from packaging.version import Version

from jj_core.plugin_api import validate_cli_plugin
from jj_core.plugins.discovery import discover_plugin_entry_points


def verify(
    name: str,
    namespace: str,
    distribution: str,
    expected_version: str,
) -> None:
    candidates = discover_plugin_entry_points().get(name, [])
    if len(candidates) != 1:
        raise RuntimeError(
            f"Expected one entry point for '{name}', found {len(candidates)}."
        )

    candidate = candidates[0]
    entry_distribution = getattr(candidate, "dist", None)
    if entry_distribution is not None:
        entry_distribution_name = entry_distribution.metadata.get("Name", "")
        if canonicalize_name(entry_distribution_name) != canonicalize_name(distribution):
            raise RuntimeError(
                f"Plugin '{name}' entry point belongs to distribution "
                f"'{entry_distribution_name}', expected '{distribution}'."
            )

    try:
        installed_version = distribution_version(distribution)
    except PackageNotFoundError as exc:
        raise RuntimeError(
            f"Plugin distribution '{distribution}' is not installed."
        ) from exc

    if Version(installed_version) != Version(expected_version):
        raise RuntimeError(
            f"Plugin '{name}' installed version is {installed_version}; "
            f"descriptor requires {expected_version}."
        )

    plugin = validate_cli_plugin(candidate.load(), expected_name=name)
    if plugin.namespace != namespace:
        raise RuntimeError(
            f"Plugin '{name}' registered namespace '{plugin.namespace}', "
            f"expected '{namespace}'."
        )


def main() -> int:
    if len(sys.argv) != 5:
        print(
            "Usage: python -m jj_core.plugins.verify "
            "<name> <namespace> <distribution> <version>",
            file=sys.stderr,
        )
        return 2
    try:
        verify(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4])
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
