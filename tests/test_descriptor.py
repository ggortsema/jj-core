from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

import pytest

from jj_core.plugins.catalog import PluginCatalog
from jj_core.plugins.descriptor import PluginResolver


def _write_plugin_project(project: Path, *, name: str = "demo") -> None:
    project.mkdir(parents=True)
    package = project / "src" / "jj_demo"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("plugin = object()\n", encoding="utf-8")
    (project / "pyproject.toml").write_text(
        f"""
        [project]
        name = "jj-{name}"
        version = "0.1.0"
        requires-python = ">=3.12"
        dependencies = ["jj-core>=0.1,<1"]

        [project.entry-points."jj.plugins"]
        {name} = "jj_demo:plugin"

        [build-system]
        requires = ["uv_build>=0.10.0,<0.13.0"]
        build-backend = "uv_build"

        [tool.uv.build-backend]
        module-name = "jj_demo"
        module-root = "src"
        """,
        encoding="utf-8",
    )
    (project / "jj-plugin.toml").write_text(
        f"""
        schema_version = 1
        [plugin]
        name = "{name}"
        distribution = "jj-{name}"
        version = "0.1.0"
        namespace = "{name}"
        description = "Demo plugin"
        [compatibility]
        jj_core = ">=0.1,<1"
        """,
        encoding="utf-8",
    )


def test_local_directory_resolves_as_editable(tmp_path: Path) -> None:
    project = tmp_path / "jj-demo"
    _write_plugin_project(project)

    resolved = PluginResolver(PluginCatalog({})).resolve(str(project))

    assert resolved.state.name == "demo"
    assert resolved.state.source == str(project.resolve())
    assert resolved.state.editable is True


def test_catalog_name_resolves_repository_and_pins_commit(tmp_path: Path) -> None:
    git = shutil.which("git")
    if git is None:
        pytest.skip("git is not installed")

    project = tmp_path / "jj-demo"
    _write_plugin_project(project)
    _git(git, project, "init")
    _git(git, project, "config", "user.email", "jj-tests@example.invalid")
    _git(git, project, "config", "user.name", "JJ Tests")
    _git(git, project, "add", ".")
    _git(git, project, "commit", "-m", "initial")
    commit = _git(git, project, "rev-parse", "HEAD").stdout.strip()

    resolved = PluginResolver(
        PluginCatalog({"demo": project.as_uri()})
    ).resolve("demo")

    assert resolved.state.source == f"git+{project.as_uri()}@{commit}"
    assert resolved.state.editable is False


def _git(git: str, repository: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [git, "-C", str(repository), *args],
        text=True,
        capture_output=True,
        check=True,
    )
