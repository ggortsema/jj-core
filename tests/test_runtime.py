from pathlib import Path

from jj_core.plugins.models import CoreInstallSource, PluginState
from jj_core.plugins.runtime import RuntimeReconciler


def test_runtime_command_uses_supported_uv_tool_composition() -> None:
    runtime = RuntimeReconciler(
        uv_executable="uv",
        core_source=CoreInstallSource(source="/work/jj-core", editable=True),
        python_request="3.12",
    )
    plugins = {
        "hello-world": PluginState(
            name="hello-world",
            distribution="jj-hello-world",
            version="0.1.0",
            namespace="hello-world",
            description="Reference plugin",
            source="/work/jj-hello-world",
            editable=True,
        ),
        "github": PluginState(
            name="github",
            distribution="jj-github",
            version="0.1.0",
            namespace="github",
            description="GitHub plugin",
            source="git+https://example.invalid/jj-github.git",
            editable=False,
        ),
    }

    assert runtime.build_command(plugins) == [
        "uv",
        "tool",
        "install",
        "--force",
        "--no-progress",
        "--no-sources",
        "--python",
        "3.12",
        "--with",
        "git+https://example.invalid/jj-github.git",
        "--with-editable",
        "/work/jj-hello-world",
        "--editable",
        "/work/jj-core",
    ]
