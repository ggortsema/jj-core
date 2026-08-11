# Publishing jj-core to PyPI

Only `jj-core` is published to PyPI in this architecture. Plugins are installed
from Git repositories or local development directories through `jj plugin`.

## Intended user result

```bash
uv tool install jj-core
jj --help
jj plugin install hello-world
jj hello-world say-hello Grant
```

## One-time account setup

1. Create or sign in to a PyPI account.
2. Verify the account's primary email address.
3. Enable PyPI two-factor authentication.
4. Create the public GitHub repository `ggortsema/jj-core` and push this project.
5. In the GitHub repository, create an environment named `pypi`.
6. On PyPI, add a pending Trusted Publisher with:

   - **PyPI project name:** `jj-core`
   - **GitHub owner:** `ggortsema`
   - **GitHub repository:** `jj-core`
   - **Workflow filename:** `release.yml`
   - **Environment:** `pypi`

A pending publisher allows the first successful trusted publication to create
the PyPI project. Package names are global and are not guaranteed until that
first publication succeeds.

## Release

The release workflow requires the Git tag to exactly match the version in
`pyproject.toml`.

For the initial release:

```bash
git tag -a v0.1.0 -m "jj-core 0.1.0"
git push origin v0.1.0
```

The workflow:

1. installs the pinned uv version;
2. verifies the tag matches the project version;
3. runs core tests;
4. builds wheel and source distributions;
5. smoke-tests both artifacts;
6. publishes through GitHub OIDC and PyPI Trusted Publishing.

## Reference plugin setup

Create `ggortsema/jj-hello-world` as a normal public Git repository. It does not
need a PyPI project, PyPI token, Trusted Publisher, or publishing workflow.

`jj-core`'s packaged catalog maps `hello-world` to that repository. Once both
GitHub repositories exist and core is released, the normal flow is:

```bash
uv tool install jj-core
jj plugin install hello-world
jj hello-world say-hello Grant
```
