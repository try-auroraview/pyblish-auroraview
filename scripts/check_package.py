"""Verify built assets and an actual isolated wheel import/engine run."""

import os
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parent.parent
wheel = max((root / "dist").glob("*.whl"), key=lambda p: p.stat().st_mtime)
sdist = max((root / "dist").glob("*.tar.gz"), key=lambda p: p.stat().st_mtime)
with zipfile.ZipFile(str(wheel)) as archive:
    names = archive.namelist()
    assert "pyblish_auroraview/web/index.html" in names
    assert "pyblish_auroraview/settings.py" in names
    assert "pyblish_auroraview/compat.py" in names
    assert any(name.endswith(".js") and "/web/assets/" in name for name in names)
    assert any(name.endswith(".css") and "/web/assets/" in name for name in names)
    assert not any("node_modules" in name or name.endswith(".pyc") for name in names)
    metadata = archive.read(next(n for n in names if n.endswith("/METADATA"))).decode()
    assert "Requires-Python: >=3.7" in metadata
    with tempfile.TemporaryDirectory(prefix="pyblish-wheel-") as directory:
        archive.extractall(directory)
        code = (
            "import sys; sys.path.insert(0, {!r}); ".format(directory)
            + "sys.path.insert(1, {!r}); ".format(os.environ.get("PUBLISHER_TEST_DEPS", ""))
            + "import pyblish_auroraview as app; "
            + "assert app.__file__.startswith({!r}); ".format(directory)
            + "assert 'qtpy' not in sys.modules; "
            + "assert isinstance(app.settings.WindowTitle, str); "
            + "from pyblish_auroraview.engine import Publisher; "
            + "p=Publisher([]); p.start(); p.tick(); "
            + "assert p.status=='validated'; p.close(); print('Isolated wheel: PASS')"
        )
        subprocess.check_call(
            [os.environ.get("PUBLISHER_TEST_PYTHON", sys.executable), "-c", code], cwd=directory
        )
with tarfile.open(str(sdist)) as archive:
    names = archive.getnames()
    assert any(name.endswith("/requirements/host-tests.txt") for name in names)
    assert any(name.endswith("/web/index.html") for name in names)
    assert any(name.endswith(".js") and "/web/assets/" in name for name in names)
print("Wheel and sdist assets: PASS")
