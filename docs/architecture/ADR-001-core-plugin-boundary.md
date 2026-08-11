# ADR-001: JJ Core and Git-Managed Capability Plugins

**Status:** Accepted  
**Date:** August 11, 2026

## Context

Johnny-Johnny is intended to be a personal engineering platform rather than a
single backlog or agent application. Different installations require different
capabilities, dependencies, credentials, authorization boundaries, and remote
exposure. Company-specific code must not be required by or committed to the
public core.

## Decision

`jj-core` is a small public Python distribution, published to PyPI, that owns:

- the global `jj` CLI bootstrap;
- plugin discovery and validation;
- a packaged friendly-name-to-repository catalog;
- local desired-state configuration;
- plugin package reconciliation through uv;
- stable public plugin contracts.

Capability plugins are independent Python projects stored in Git repositories.
They are not published to PyPI in this architecture. Each repository follows the
`jj-plugin.toml` and `jj.plugins` entry-point conventions.

A user installs a known plugin by friendly name or any additional plugin by
repository URL. Local project directories are supported as editable development
installs. Repository installations are pinned to the inspected commit.

The core depends on no capability plugin. Plugins depend inward on core.
Installed does not automatically mean configured or remotely exposed.

The historical `johnny-johnny-agent` repository remains intact as source
material. Capabilities are migrated deliberately into new plugins rather than
refactoring the old application in place.

## Consequences

- `uv tool install jj-core` creates a lightweight local platform.
- `jj --help` reflects the namespaces enabled in one installation.
- Only core requires a globally unique PyPI project name.
- Public and private plugins use the same repository convention.
- Work-specific plugins can remain private without changing core.
- Agent or HTTP access can later be modeled as separate optional plugins.
- Adding/removing a plugin recreates the uv tool environment from desired state.
- Git is required for repository-backed plugin installation.
- The first permanent reference implementation is `jj-hello-world`.
