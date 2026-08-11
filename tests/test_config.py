from pathlib import Path

from jj_core.plugins.config import PluginConfigStore
from jj_core.plugins.models import PluginState


def test_plugin_configuration_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "plugins.toml"
    store = PluginConfigStore(path)
    expected = {
        "hello-world": PluginState(
            name="hello-world",
            distribution="jj-hello-world",
            version="0.1.0",
            namespace="hello-world",
            description="Reference plugin",
            source="/tmp/jj-hello-world",
            editable=True,
            enabled=True,
        )
    }

    store.save(expected)

    assert store.load() == expected
    assert path.stat().st_mode & 0o777 == 0o600
