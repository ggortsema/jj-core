from importlib.metadata import version
import subprocess
import sys

assert version("jj-core")
completed = subprocess.run(
    [sys.executable, "-m", "jj_core", "--help"],
    text=True,
    capture_output=True,
    check=True,
)
assert "plugin" in completed.stdout
