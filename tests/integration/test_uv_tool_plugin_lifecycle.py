from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess

import pytest


@pytest.mark.integration
def test_uv_tool_plugin_lifecycle_from_catalog_and_repository(tmp_path: Path) -> None:
    uv = shutil.which("uv")
    git = shutil.which("git")
    if uv is None:
        pytest.skip("uv is not installed")
    if git is None:
        pytest.skip("git is not installed")

    core = Path(__file__).resolve().parents[2]
    hello_source = core.parent / "jj-hello-world"
    assert hello_source.exists(), "Place jj-core and jj-hello-world beside each other."

    hello_repository = tmp_path / "jj-hello-world-repository"
    shutil.copytree(
        hello_source,
        hello_repository,
        ignore=shutil.ignore_patterns(".git", ".venv", "dist", "__pycache__"),
    )
    _git(git, hello_repository, "init")
    _git(git, hello_repository, "config", "user.email", "jj-tests@example.invalid")
    _git(git, hello_repository, "config", "user.name", "JJ Tests")
    _git(git, hello_repository, "add", ".")
    _git(git, hello_repository, "commit", "-m", "initial")

    tool_dir = tmp_path / "uv-tools"
    bin_dir = tmp_path / "bin"
    config_dir = tmp_path / "config"
    catalog = tmp_path / "catalog.toml"
    catalog.write_text(
        f"""
        schema_version = 1
        [plugins."hello-world"]
        repository = {str(hello_repository.as_uri())!r}
        """,
        encoding="utf-8",
    )

    env = os.environ.copy()
    env.update(
        {
            "UV_TOOL_DIR": str(tool_dir),
            "UV_TOOL_BIN_DIR": str(bin_dir),
            "JJ_CONFIG_HOME": str(config_dir),
            "JJ_PLUGIN_CATALOG": str(catalog),
        }
    )

    _run([uv, "tool", "install", "--editable", str(core)], env)
    jj = bin_dir / ("jj.exe" if os.name == "nt" else "jj")

    initial_help = _run([str(jj), "--help"], env).stdout
    assert "plugin" in initial_help
    assert "hello-world" not in initial_help

    installed = _run([str(jj), "plugin", "install", "hello-world"], env)
    assert "Installed and enabled plugin 'hello-world'." in installed.stdout
    _assert_plugin_is_available(jj, env)

    listing = _run([str(jj), "plugin", "list"], env).stdout
    assert "hello-world" in listing
    assert "git+file:" in listing

    _remove_plugin(jj, env)

    installed_by_repository = _run(
        [str(jj), "plugin", "install", hello_repository.as_uri()], env
    )
    assert "Installed and enabled plugin 'hello-world'." in installed_by_repository.stdout
    _assert_plugin_is_available(jj, env)
    _remove_plugin(jj, env)


def _assert_plugin_is_available(jj: Path, env: dict[str, str]) -> None:
    plugin_help = _run([str(jj), "--help"], env).stdout
    assert "hello-world" in plugin_help

    greeting = _run(
        [str(jj), "hello-world", "say-hello", "Grant"], env
    ).stdout.strip()
    assert greeting == "Hello, Grant!"


def _remove_plugin(jj: Path, env: dict[str, str]) -> None:
    removed = _run([str(jj), "plugin", "remove", "hello-world"], env)
    assert "Removed plugin 'hello-world'." in removed.stdout
    final_help = _run([str(jj), "--help"], env).stdout
    assert "hello-world" not in final_help


def _run(command: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )


def _git(git: str, repository: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [git, "-C", str(repository), *args],
        text=True,
        capture_output=True,
        check=True,
    )
