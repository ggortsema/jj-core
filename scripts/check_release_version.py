"""Fail a release when the Git tag and package version disagree."""

from __future__ import annotations

import os
from pathlib import Path
import sys
import tomllib


def main() -> int:
    tag = os.environ.get("GITHUB_REF_NAME")
    if not tag:
        print("GITHUB_REF_NAME is not set.", file=sys.stderr)
        return 2

    payload = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    version = payload["project"]["version"]
    expected = f"v{version}"
    if tag != expected:
        print(
            f"Release tag {tag!r} does not match pyproject version {version!r}; "
            f"expected tag {expected!r}.",
            file=sys.stderr,
        )
        return 1

    print(f"Release tag {tag} matches package version {version}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
