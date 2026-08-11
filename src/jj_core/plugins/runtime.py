"""Reconciliation of the uv-managed JJ tool environment."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, distribution
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

from jj_core.plugins.models import CoreInstallSource, PluginState

CORE_DISTRIBUTION = "jj-core"


class RuntimeReconciliationError(RuntimeError):
    """Raised when uv cannot make the JJ runtime match desired plugin state."""


class RuntimeReconciler:
    def __init__(
        self,
        *,
        uv_executable: str | None = None,
        core_source: CoreInstallSource | None = None,
        python_request: str | None = None,
    ) -> None:
        self.uv_executable = (
            uv_executable
            or os.environ.get("JJ_UV_EXECUTABLE")
            or shutil.which("uv")
            or ""
        )
        self.core_source = core_source or detect_core_install_source()
        self.python_request = (
            python_request
            or os.environ.get("JJ_PYTHON")
            or f"{sys.version_info.major}.{sys.version_info.minor}"
        )

    def build_command(self, plugins: dict[str, PluginState]) -> list[str]:
        if not self.uv_executable:
            raise RuntimeReconciliationError(
                "uv is required to manage JJ plugins but was not found on PATH."
            )

        command = [
            self.uv_executable,
            "tool",
            "install",
            "--force",
            "--no-progress",
            "--no-sources",
            "--python",
            self.python_request,
        ]
        for state in sorted(plugins.values(), key=lambda item: item.name):
            if not state.enabled:
                continue
            option = "--with-editable" if state.editable else "--with"
            command.extend([option, state.source])

        if self.core_source.editable:
            command.append("--editable")
        command.append(self.core_source.source)
        return command

    def reconcile(self, plugins: dict[str, PluginState]) -> None:
        command = self.build_command(plugins)
        completed = subprocess.run(
            command,
            text=True,
            capture_output=True,
            check=False,
        )
        if completed.returncode == 0:
            return

        details = "\n".join(
            part.strip()
            for part in (completed.stdout, completed.stderr)
            if part and part.strip()
        )
        raise RuntimeReconciliationError(
            "uv could not reconcile the JJ runtime."
            + (f"\n{details}" if details else "")
        )


def detect_core_install_source() -> CoreInstallSource:
    override = os.environ.get("JJ_CORE_INSTALL_SOURCE")
    if override:
        editable = os.environ.get("JJ_CORE_INSTALL_EDITABLE", "false").lower() in {
            "1",
            "true",
            "yes",
            "on",
        }
        return CoreInstallSource(source=override, editable=editable)

    try:
        installed = distribution(CORE_DISTRIBUTION)
    except PackageNotFoundError as exc:
        raise RuntimeReconciliationError(
            "jj-core package metadata is unavailable. Install JJ with "
            "'uv tool install jj-core' or an editable local equivalent."
        ) from exc

    direct_url_text = installed.read_text("direct_url.json")
    if direct_url_text:
        try:
            direct_url = json.loads(direct_url_text)
        except json.JSONDecodeError as exc:
            raise RuntimeReconciliationError(
                "jj-core has invalid direct_url.json installation metadata."
            ) from exc

        url = direct_url.get("url")
        if isinstance(url, str):
            parsed = urlparse(url)
            if parsed.scheme == "file":
                path = Path(url2pathname(unquote(parsed.path))).resolve()
                editable = bool(direct_url.get("dir_info", {}).get("editable", False))
                return CoreInstallSource(source=str(path), editable=editable)

            vcs_info = direct_url.get("vcs_info")
            if isinstance(vcs_info, dict):
                vcs = vcs_info.get("vcs", "git")
                source = url if url.startswith(f"{vcs}+") else f"{vcs}+{url}"
                commit_id = vcs_info.get("commit_id")
                requested_revision = vcs_info.get("requested_revision")
                revision = (
                    commit_id
                    if isinstance(commit_id, str) and commit_id
                    else requested_revision
                )
                if isinstance(revision, str) and revision:
                    source = f"{source}@{revision}"
                return CoreInstallSource(source=source, editable=False)

            return CoreInstallSource(
                source=f"{CORE_DISTRIBUTION} @ {url}",
                editable=False,
            )

    return CoreInstallSource(
        source=f"{CORE_DISTRIBUTION}=={installed.version}",
        editable=False,
    )
