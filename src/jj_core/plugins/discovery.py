"""Installed JJ plugin entry-point discovery."""

from __future__ import annotations

from importlib.metadata import EntryPoint, entry_points

from jj_core.plugin_api import PLUGIN_ENTRY_POINT_GROUP


def discover_plugin_entry_points() -> dict[str, list[EntryPoint]]:
    discovered: dict[str, list[EntryPoint]] = {}
    for entry_point in entry_points(group=PLUGIN_ENTRY_POINT_GROUP):
        discovered.setdefault(entry_point.name, []).append(entry_point)
    return discovered
