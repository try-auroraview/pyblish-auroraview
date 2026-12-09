"""Explicit sys.path also supports Windows' isolated embedded Python 3.7."""

import logging
import os
import sys
import unittest
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "src"))
if os.environ.get("PUBLISHER_TEST_DEPS"):
    sys.path.insert(0, os.environ["PUBLISHER_TEST_DEPS"])
logging.getLogger("pyblish").addHandler(logging.NullHandler())
logging.getLogger("pyblish").propagate = False
suite = unittest.defaultTestLoader.discover(str(root / "tests"))
raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
