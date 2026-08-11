"""Git repository inspection for convention-based JJ plugins."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Iterator
from urllib.parse import urlparse

from jj_core.plugins.descriptor_constants import DESCRIPTOR_FILENAME

_SCP_STYLE_REPOSITORY = re.compile(r"^[^@\s]+@[^:\s]+:.+$")
_REPOSITORY_SCHEMES = {"file", "git", "http", "https", "ssh"}


class PluginRepositoryError(RuntimeError):
    """Raised when a plugin repository cannot be inspected."""


@dataclass(frozen=True, slots=True)
class RepositoryCheckout:
    """A temporary checkout and the immutable install source derived from it."""

    repository: str
    checkout_path: Path
    descriptor_path: Path
    commit: str
    install_source: str


def is_repository_reference(value: str) -> bool:
    """Return whether a string is recognizable as a Git repository reference."""
    candidate = value.strip()
    if candidate.startswith("git+"):
        candidate = candidate[4:]
    if _SCP_STYLE_REPOSITORY.fullmatch(candidate):
        return True
    return urlparse(candidate).scheme.lower() in _REPOSITORY_SCHEMES


@contextmanager
def checkout_repository(repository: str) -> Iterator[RepositoryCheckout]:
    """Clone a repository shallowly, read its conventional descriptor, and pin HEAD."""
    git = shutil.which("git")
    if git is None:
        raise PluginRepositoryError(
            "Git is required to install a plugin from a repository but was not found "
            "on PATH."
        )

    clone_url = _clone_url(repository)
    with tempfile.TemporaryDirectory(prefix="jj-plugin-") as temporary_directory:
        checkout_path = Path(temporary_directory) / "repository"
        _run_git(
            [
                git,
                "clone",
                "--quiet",
                "--depth",
                "1",
                "--no-tags",
                clone_url,
                str(checkout_path),
            ],
            action=f"clone plugin repository {repository}",
        )
        descriptor_path = checkout_path / DESCRIPTOR_FILENAME
        if not descriptor_path.is_file():
            raise PluginRepositoryError(
                f"Repository '{repository}' does not contain {DESCRIPTOR_FILENAME} "
                "at its root."
            )

        completed = _run_git(
            [git, "-C", str(checkout_path), "rev-parse", "HEAD"],
            action=f"resolve the checked-out commit for {repository}",
        )
        commit = completed.stdout.strip()
        if not re.fullmatch(r"[0-9a-fA-F]{40,64}", commit):
            raise PluginRepositoryError(
                f"Repository '{repository}' returned an invalid commit id '{commit}'."
            )

        yield RepositoryCheckout(
            repository=repository,
            checkout_path=checkout_path,
            descriptor_path=descriptor_path,
            commit=commit,
            install_source=f"git+{_pep508_git_url(clone_url)}@{commit}",
        )


def _clone_url(repository: str) -> str:
    value = repository.strip()
    if value.startswith("git+"):
        value = value[4:]
    if not is_repository_reference(value):
        raise PluginRepositoryError(f"'{repository}' is not a supported Git repository URL.")

    parsed = urlparse(value)
    if parsed.scheme.lower() in {"http", "https"} and (
        parsed.username is not None or parsed.password is not None
    ):
        raise PluginRepositoryError(
            "Repository URLs must not embed credentials. Configure Git credentials "
            "or use an SSH repository URL instead."
        )
    return value


def _pep508_git_url(clone_url: str) -> str:
    if _SCP_STYLE_REPOSITORY.fullmatch(clone_url):
        user_host, path = clone_url.split(":", 1)
        return f"ssh://{user_host}/{path}"
    return clone_url


def _run_git(command: list[str], *, action: str) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        command,
        text=True,
        capture_output=True,
        check=False,
    )
    if completed.returncode == 0:
        return completed
    details = "\n".join(
        part.strip()
        for part in (completed.stdout, completed.stderr)
        if part and part.strip()
    )
    raise PluginRepositoryError(
        f"Unable to {action}." + (f"\n{details}" if details else "")
    )
