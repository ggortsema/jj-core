# JJ Core 0.1.0 MVP Acceptance Criteria

## User installation

- `jj-core` is a normal Python distribution intended for publication to PyPI.
- `uv tool install jj-core` installs the global `jj` executable.
- `jj --help` works with no plugins configured and shows the core-owned `plugin`
  namespace.

## Plugin acquisition

- `jj plugin install hello-world` resolves the friendly name through the catalog
  packaged in `jj-core`.
- The catalog maps the friendly name to a Git repository, not to a PyPI project.
- `jj plugin install <git-repository>` installs any compatible plugin repository
  that follows the JJ convention.
- `jj plugin install <local-directory>` installs a local plugin editable for
  development.
- Repository installs are pinned to the exact commit inspected during install.

## Plugin convention

- Each plugin repository contains `jj-plugin.toml` at its root.
- Each plugin is a normal installable Python project with a matching
  `jj.plugins` entry point.
- The entry point resolves to a `jj_core.plugin_api.CliPlugin`.
- Plugins own their namespace, Typer application, commands, help, and tests.
- Plugins are not published or registered as projects on PyPI in this MVP.

## Runtime behavior

- JJ persists desired plugin state in `~/.config/jj/plugins.toml`.
- JJ asks uv to recreate the isolated tool environment from core plus all
  configured enabled plugins.
- JJ does not mutate uv's environment with pip.
- A plugin is verified in a fresh process before its configuration is committed.
- A configured plugin that is missing or broken emits a warning without making
  healthy core commands unavailable.

## Installation-aware CLI

After `hello-world` is installed and enabled:

- `jj --help` shows both `plugin` and `hello-world` namespaces.
- `jj hello-world --help` shows the plugin-owned commands.
- `jj hello-world say-hello Grant` writes exactly `Hello, Grant!` to stdout.
- `jj plugin list` reports the plugin's desired and installed state.
- `jj plugin remove hello-world` removes it from desired state and rebuilds the
  runtime.
- After removal, `jj --help` no longer shows `hello-world`, while core remains
  usable.

## Publishing boundary

- Only `jj-core` contains a PyPI release workflow.
- The release workflow is triggered by a matching `v<version>` Git tag and uses
  PyPI Trusted Publishing through GitHub OIDC.
- `jj-hello-world` is a permanent Git-hosted reference implementation and has CI
  but no PyPI publication workflow.

## Explicit non-goals for 0.1.0

- Agent or LLM runtime.
- HTTP/server exposure.
- GitHub, Jira, Cloudflare, or company-specific capabilities.
- Plugin dependency graphs or agent bridges.
- Plugin marketplace search, automatic updates, or arbitrary install scripts.
