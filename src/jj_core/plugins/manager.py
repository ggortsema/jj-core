"""Transactional plugin lifecycle orchestration."""

from __future__ import annotations

import subprocess
import sys

from jj_core.plugins.config import PluginConfigStore
from jj_core.plugins.descriptor import PluginResolver
from jj_core.plugins.discovery import discover_plugin_entry_points
from jj_core.plugins.models import PluginState
from jj_core.plugins.runtime import RuntimeReconciler

RESERVED_NAMESPACES = {"plugin"}


class PluginManagementError(RuntimeError):
    """Raised when a requested plugin lifecycle operation cannot complete."""


class PluginManager:
    def __init__(
        self,
        *,
        store: PluginConfigStore | None = None,
        resolver: PluginResolver | None = None,
        runtime: RuntimeReconciler | None = None,
    ) -> None:
        self.store = store or PluginConfigStore()
        self.resolver = resolver or PluginResolver()
        self.runtime = runtime or RuntimeReconciler()

    def install(self, reference: str) -> PluginState:
        resolved = self.resolver.resolve(reference)
        state = resolved.state
        current = self.store.load()
        self._validate_namespace(state, current)

        desired = dict(current)
        desired[state.name] = state
        self.runtime.reconcile(desired)

        try:
            self._verify_in_fresh_process(state)
        except Exception as verification_error:
            try:
                self.runtime.reconcile(current)
            except Exception as rollback_error:
                raise PluginManagementError(
                    f"Plugin '{state.name}' failed verification and rollback also failed.\n"
                    f"Verification: {verification_error}\nRollback: {rollback_error}"
                ) from verification_error
            raise PluginManagementError(
                f"Plugin '{state.name}' failed verification; the previous JJ runtime "
                f"was restored.\n{verification_error}"
            ) from verification_error

        self.store.save(desired)
        return state

    def remove(self, name: str) -> PluginState:
        current = self.store.load()
        try:
            removed = current[name]
        except KeyError as exc:
            raise PluginManagementError(f"Plugin '{name}' is not configured.") from exc

        desired = dict(current)
        del desired[name]
        self.runtime.reconcile(desired)
        self.store.save(desired)
        return removed

    def configured(self) -> dict[str, PluginState]:
        return self.store.load()

    def installed_entry_point_names(self) -> set[str]:
        return set(discover_plugin_entry_points())

    @staticmethod
    def _validate_namespace(
        candidate: PluginState, current: dict[str, PluginState]
    ) -> None:
        if candidate.namespace in RESERVED_NAMESPACES:
            raise PluginManagementError(
                f"Namespace '{candidate.namespace}' is reserved by jj-core."
            )
        for state in current.values():
            if state.name != candidate.name and state.namespace == candidate.namespace:
                raise PluginManagementError(
                    f"Namespace '{candidate.namespace}' is already owned by "
                    f"plugin '{state.name}'."
                )

    @staticmethod
    def _verify_in_fresh_process(state: PluginState) -> None:
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "jj_core.plugins.verify",
                state.name,
                state.namespace,
                state.distribution,
                state.version,
            ],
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
        raise PluginManagementError(details or "Fresh-process plugin verification failed.")
