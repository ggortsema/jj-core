"""Internal immutable plugin lifecycle models."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PluginState:
    name: str
    distribution: str
    version: str
    namespace: str
    description: str
    source: str
    editable: bool
    enabled: bool = True


@dataclass(frozen=True, slots=True)
class ResolvedPlugin:
    state: PluginState
    descriptor_location: str


@dataclass(frozen=True, slots=True)
class CoreInstallSource:
    source: str
    editable: bool
