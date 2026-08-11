from typer.testing import CliRunner

from jj_core.cli import create_app

runner = CliRunner()


def test_core_help_has_plugin_namespace(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("JJ_CONFIG_HOME", str(tmp_path))

    result = runner.invoke(create_app(), ["--help"])

    assert result.exit_code == 0
    assert "plugin" in result.stdout
    assert "hello-world" not in result.stdout


def test_missing_configured_plugin_warns_but_core_help_still_works(
    monkeypatch, tmp_path, capsys
) -> None:
    from jj_core.plugins.config import PluginConfigStore
    from jj_core.plugins.models import PluginState

    monkeypatch.setenv("JJ_CONFIG_HOME", str(tmp_path))
    PluginConfigStore().save(
        {
            "missing": PluginState(
                name="missing",
                distribution="jj-missing",
                version="0.1.0",
                namespace="missing",
                description="Missing test plugin",
                source="jj-missing==0.1.0",
                editable=False,
                enabled=True,
            )
        }
    )

    app = create_app()
    warning = capsys.readouterr().err
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    assert "plugin" in result.stdout
    assert "missing" not in result.stdout
    assert "configured but not installed" in warning
