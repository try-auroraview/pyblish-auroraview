"""Official host packages route to the real GUI export; rendering is doubled."""

import importlib
import sys
import types
import unittest
from unittest.mock import Mock, patch

import pyblish.api

import pyblish_auroraview


class HostGuiTests(unittest.TestCase):
    def setUp(self):
        runtime = patch("pyblish_auroraview.compat.require_runtime")
        runtime.start()
        self.addCleanup(runtime.stop)
        self.guis = list(pyblish.api.registered_guis())
        self.hosts = list(pyblish.api.registered_hosts())
        self.paths = list(pyblish.api.registered_paths())
        self.title = pyblish_auroraview.settings.WindowTitle
        for gui in self.guis:
            pyblish.api.deregister_gui(gui)
        self.parent = types.SimpleNamespace(objectName=lambda: "MayaWindow")
        parent = self.parent

        class Widget:
            @staticmethod
            def find(hwnd):
                return parent

        widgets = types.SimpleNamespace(
            QWidget=Widget,
            QApplication=types.SimpleNamespace(
                instance=lambda: types.SimpleNamespace(topLevelWidgets=lambda: [parent])
            ),
        )
        qt = types.ModuleType("Qt")
        qt.QtWidgets = widgets
        qt.QtGui = types.SimpleNamespace()
        maya = types.ModuleType("maya")
        maya.cmds = types.SimpleNamespace(about=Mock(return_value="5.15.2"))
        maya.mel = types.SimpleNamespace()
        self.maya = maya
        pymxs = types.ModuleType("pymxs")
        pymxs.runtime = types.SimpleNamespace(windows=types.SimpleNamespace(getMAXHWND=lambda: 123))
        self.lite = types.ModuleType("pyblish_lite")
        self.lite.show = Mock(return_value=object())
        self.qml = types.ModuleType("pyblish_qml")
        self.qml.show = Mock(return_value=object())
        self.modules = patch.dict(
            sys.modules,
            {
                "maya": maya,
                "hou": types.ModuleType("hou"),
                "pymxs": pymxs,
                "Qt": qt,
                "pyblish_maya.vendor.Qt": qt,
                "PySide6": qt,
                "pyblish_lite": self.lite,
                "pyblish_qml": self.qml,
            },
        )
        self.modules.start()
        self.addCleanup(self.modules.stop)

    def tearDown(self):
        for gui in list(pyblish.api.registered_guis()):
            pyblish.api.deregister_gui(gui)
        for gui in self.guis:
            pyblish.api.register_gui(gui)
        for host in list(pyblish.api.registered_hosts()):
            if host not in self.hosts:
                pyblish.api.deregister_host(host)
        for path in list(pyblish.api.registered_paths()):
            if path not in self.paths:
                pyblish.api.deregister_plugin_path(path)
        pyblish_auroraview.settings.WindowTitle = self.title

    def exercise(self, module_name, host_name, parent, automatic=False):
        host = importlib.import_module(module_name)
        guis = ["pyblish_lite", "pyblish_qml", "pyblish_auroraview"]
        for gui in guis:
            pyblish.api.register_gui(gui)
        renderer = importlib.import_module("pyblish_auroraview.window")
        with patch.object(renderer, "show", return_value=object()) as render:
            if host_name == "maya":
                host.setup(menu=False)
            else:
                window = host.setup()
            if not automatic:
                window = host.show()
            self.assertIs(window, render.return_value)
            render.assert_called_once_with(parent=parent)
            self.assertEqual(pyblish.api.registered_guis(), guis)
            self.assertIn(host_name, pyblish.api.registered_hosts())
            self.assertTrue(pyblish.api.registered_paths())

            # Removing one GUI restores the next registered choice. The host
            # menu and all publishing registrations remain the same.
            pyblish.api.deregister_gui("pyblish_auroraview")
            args = (parent,) if automatic else ()
            self.assertIs(host.show(*args), self.qml.show.return_value)
            pyblish.api.deregister_gui("pyblish_qml")
            self.assertIs(host.show(*args), self.lite.show.return_value)
            self.assertEqual(render.call_count, 1)

    def test_maya_setup_and_show_use_the_registered_gui(self):
        self.exercise("pyblish_maya", "maya", self.parent)

    def test_maya_qt6_host_keeps_the_same_gui_entry_and_parent(self):
        self.maya.cmds.about.return_value = "6.5.3"
        self.exercise("pyblish_maya", "maya", self.parent)
        self.maya.cmds.about.assert_called_once_with(qtVersion=True)

    def test_houdini_setup_and_show_use_the_registered_gui(self):
        self.exercise("pyblish_houdini", "houdini", None)

    def test_max_existing_setup_preserves_gui_parent_and_title(self):
        self.exercise("pyblish_3dsmax.app", "3dsmax", self.parent, automatic=True)
        self.assertEqual(pyblish_auroraview.settings.WindowTitle, "Pyblish (3dsmax)")

    def test_gui_export_keeps_empty_context_targets_and_parent_identity(self):
        context = pyblish.api.Context()
        targets = []
        renderer = importlib.import_module("pyblish_auroraview.window")
        with patch.object(renderer, "show", return_value=object()) as render:
            window = pyblish_auroraview.show(self.parent, context=context, targets=targets)
        self.assertIs(window, render.return_value)
        self.assertIs(render.call_args[1]["parent"], self.parent)
        self.assertIs(render.call_args[1]["context"], context)
        self.assertIs(render.call_args[1]["targets"], targets)


if __name__ == "__main__":
    unittest.main()
