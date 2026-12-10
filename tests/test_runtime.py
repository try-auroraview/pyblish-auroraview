"""Validate the loaded native extension before constructing any Qt object."""

import importlib
import sys
import types
import unittest
from unittest.mock import patch

import pyblish_auroraview


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.renderer = importlib.import_module("pyblish_auroraview.window")

    def modules(self, native_version, package_version="0.5.15"):
        core = types.ModuleType("auroraview")
        core.__version__ = package_version
        native = types.ModuleType("auroraview._core")
        native.__version__ = native_version
        core._core = native
        return {"auroraview": core, "auroraview._core": native}

    def test_old_native_binary_cannot_hide_behind_new_package_metadata(self):
        with patch.dict(sys.modules, self.modules("0.5.11")):
            with patch.object(self.renderer, "show") as renderer:
                with self.assertRaisesRegex(RuntimeError, "native.*0.5.11"):
                    pyblish_auroraview.show()
                renderer.assert_not_called()

    def test_supported_native_runtime_preserves_host_arguments(self):
        for version in ("0.5.15", "0.5.16", "0.5.15+local"):
            with self.subTest(version=version):
                parent = object()
                with patch.dict(sys.modules, self.modules(version, version)):
                    with patch.object(self.renderer, "show", return_value=parent) as renderer:
                        self.assertIs(pyblish_auroraview.show(parent, debug=True), parent)
                        renderer.assert_called_once_with(parent=parent, debug=True)

    def test_unknown_or_mismatched_native_version_fails_closed(self):
        for version in (None, "unknown", "0.5", "0.5.16"):
            with self.subTest(version=version):
                with patch.dict(sys.modules, self.modules(version)):
                    with patch.object(self.renderer, "show") as renderer:
                        with self.assertRaises(RuntimeError):
                            pyblish_auroraview.show()
                        renderer.assert_not_called()


if __name__ == "__main__":
    unittest.main()
