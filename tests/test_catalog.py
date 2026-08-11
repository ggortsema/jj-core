from pathlib import Path

import pytest

from jj_core.plugins.catalog import PluginCatalog, PluginCatalogError


def test_configured_catalog_read_failure_is_reported_as_catalog_error(
    tmp_path: Path,
) -> None:
    missing = tmp_path / "missing-catalog.toml"

    with pytest.raises(PluginCatalogError, match="Unable to read"):
        PluginCatalog.load(str(missing))
