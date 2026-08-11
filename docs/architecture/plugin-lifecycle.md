# JJ Plugin Lifecycle

## Scope

`jj-core` is published to PyPI. Capability plugins are managed by JJ and live
in Git repositories; they are not published or registered as projects on PyPI.

## Installation states

A plugin can be:

1. known by friendly name in the core catalog;
2. installable by an explicit repository URL;
3. installed from a local development directory;
4. configured but missing from the runtime;
5. configured, installed, and enabled.

JJ loads only state 5. A configured-but-missing plugin produces a warning but
does not prevent core or healthy plugins from running.

## Friendly-name installation

```text
friendly name
  -> packaged core catalog
  -> Git repository URL
  -> shallow checkout
  -> root jj-plugin.toml
  -> descriptor/project/compatibility validation
  -> checked-out commit pin
  -> proposed desired state
  -> uv tool environment reconciliation
  -> fresh-process entry-point verification
  -> atomic local configuration write
```

## Direct repository installation

```text
Git repository URL
  -> same lifecycle beginning at shallow checkout
```

The repository must contain `jj-plugin.toml` at its root. Existing user Git
credentials are responsible for access to private repositories.

## Local development installation

```text
local project directory
  -> root jj-plugin.toml
  -> descriptor/project/compatibility validation
  -> editable package source
  -> uv tool environment reconciliation
  -> fresh-process entry-point verification
  -> atomic local configuration write
```

## Removal

```text
configured plugin name
  -> proposed desired state without plugin
  -> uv tool environment reconciliation
  -> atomic local configuration write
```

## Namespace composition

Every CLI plugin owns a Typer app and declares one lowercase hyphenated
namespace. Core reserves `plugin`. Namespace conflicts are rejected.

At startup, core reads desired state, discovers `jj.plugins` entry points, loads
healthy enabled plugins, and attaches their Typer apps before argument parsing
or help rendering. Therefore `jj --help` describes the actual installation.

## Runtime ownership

uv owns the isolated tool environment. JJ owns desired plugin state and asks uv
to recreate the environment using supported `uv tool install --with` and
`--with-editable` options. JJ never installs packages into the environment with
`pip`.

## Trust boundary

The descriptor is declarative and cannot contain install scripts. Installing a
Python project still means trusting that repository and its Python build/code,
just as installing any Python package does. JJ validates identity,
compatibility, project metadata, entry-point ownership, and namespace before
committing configuration.
