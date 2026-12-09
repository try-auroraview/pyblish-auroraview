"""Python 3.7-compatible unit gate, independent of native DCC installations."""

import ast
import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
interpreter = os.environ.get("PUBLISHER_TEST_PYTHON", sys.executable)
paths = [str(root / "src")]
if os.environ.get("PUBLISHER_TEST_DEPS"):
    paths.append(os.environ["PUBLISHER_TEST_DEPS"])
env = dict(os.environ, PYTHONPATH=os.pathsep.join(paths))
for path in (root / "src").rglob("*.py"):
    if sys.version_info >= (3, 8):
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path), feature_version=7)
raise SystemExit(
    subprocess.call([interpreter, str(root / "scripts/unit.py")], env=env, cwd=str(root))
)
