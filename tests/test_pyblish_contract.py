"""Compare legacy execution with Pyblish Base rather than a second engine."""

import tempfile
import threading
import unittest
from pathlib import Path

import pyblish.api
import pyblish.util
from test_publisher import drain

from pyblish_auroraview.engine import Publisher


def fixture(fail=False):
    class Collect(pyblish.api.ContextPlugin):
        order = 0

        def process(self, context):
            for name, family, enabled in (
                ("model", "model", True),
                ("disabled", "model", False),
                ("image", "image", True),
            ):
                context.create_instance(name).data.update(family=family, publish=enabled)

    class Validate(pyblish.api.InstancePlugin):
        order = 1
        families = ["model"]

        def process(self, instance):
            self.log.info("Checked %s", instance.name)
            if fail:
                raise ValueError("Model review failed")

    class Audit(pyblish.api.ContextPlugin):
        order = 1.1

        def process(self, context):
            self.log.info("Reviewed %d instances", len(context))

    class Extract(pyblish.api.InstancePlugin):
        order = 2
        families = ["model"]

        def process(self, instance):
            instance.data["extracted"] = True

    class Integrate(pyblish.api.ContextPlugin):
        order = 3

        def process(self, context):
            context.data["integrated"] = True

    class Inactive(Integrate):
        active = False

    class OtherTarget(Integrate):
        targets = ["other"]

    return [Collect, Validate, Audit, Extract, Integrate, Inactive, OtherTarget]


def signature(context):
    return [
        (
            r["plugin"].__name__,
            r["instance"].name if r["instance"] is not None else None,
            r["success"],
            type(r["error"]).__name__ if r["error"] is not None else None,
            [(record.levelname, record.getMessage()) for record in r["records"]],
        )
        for r in context.data.get("results", [])
    ]


class PyblishContractTests(unittest.TestCase):
    def callbacks(self, events):
        owner = threading.get_ident()

        def processed(result):
            self.assertEqual(threading.get_ident(), owner)
            events.append(("processed", result["plugin"].__name__, result["success"]))

        def failed(plugin, context, instance, error):
            self.assertEqual(threading.get_ident(), owner)
            events.append(("failed", plugin.__name__, str(error)))

        def published(context):
            self.assertEqual(threading.get_ident(), owner)
            events.append(("published", len(context)))

        def validated(context):
            self.assertEqual(threading.get_ident(), owner)
            events.append(("validated", len(context)))

        callbacks = {
            "pluginProcessed": processed,
            "pluginFailed": failed,
            "published": published,
            "validated": validated,
        }
        for name, callback in callbacks.items():
            pyblish.api.register_callback(name, callback)
        return callbacks

    @staticmethod
    def disconnect(callbacks):
        for name, callback in callbacks.items():
            pyblish.api.deregister_callback(name, callback)

    def test_legacy_results_and_completion_callbacks_match_pyblish(self):
        for fail in (False, True):
            with self.subTest(fail=fail):
                selected = fixture(fail)
                reference = pyblish.api.Context()
                expected_events = []
                callbacks = self.callbacks(expected_events)
                try:
                    pyblish.util.publish(reference, selected)
                finally:
                    self.disconnect(callbacks)

                publisher = Publisher(selected)
                self.addCleanup(publisher.close)
                actual_events = []
                callbacks = self.callbacks(actual_events)
                try:
                    publisher.start("publish")
                    drain(publisher)
                finally:
                    self.disconnect(callbacks)
                self.assertEqual(signature(publisher.context), signature(reference))
                self.assertEqual(actual_events, expected_events)
                self.assertEqual(publisher.status, "failed" if fail else "published")
                self.assertEqual(actual_events[-1], ("published", 3))
                self.assertEqual(publisher.context.data.get("integrated", False), not fail)

    def test_failed_validation_still_emits_validated_once(self):
        publisher = Publisher(fixture(True))
        self.addCleanup(publisher.close)
        events = []
        callbacks = self.callbacks(events)
        try:
            publisher.start("validate")
            drain(publisher)
            self.assertEqual(publisher.status, "failed")
            self.assertEqual([e for e in events if e[0] == "validated"], [("validated", 3)])
            self.assertFalse(any(e[0] == "published" for e in events))
        finally:
            self.disconnect(callbacks)

    def test_cancelled_attempt_has_no_completion_event(self):
        publisher = Publisher(fixture())
        self.addCleanup(publisher.close)
        events = []
        callbacks = self.callbacks(events)
        try:
            publisher.start("publish")
            publisher.stop()
            drain(publisher)
            self.assertEqual(publisher.status, "cancelled")
            self.assertEqual(events, [])
        finally:
            self.disconnect(callbacks)

    def test_selection_events_keep_original_plugin_and_instance_identity(self):
        class Optional(pyblish.api.ContextPlugin):
            optional = True
            active = False

        publisher = Publisher([Optional])
        self.addCleanup(publisher.close)
        instance = publisher.context.create_instance("asset")
        events = []

        def plugin_toggled(plugin, new_value, old_value):
            events.append((plugin, new_value, old_value, threading.get_ident()))

        def instance_toggled(instance, new_value, old_value):
            events.append((instance, new_value, old_value, threading.get_ident()))

        for name, callback in (
            ("pluginToggled", plugin_toggled),
            ("instanceToggled", instance_toggled),
        ):
            pyblish.api.register_callback(name, callback)
            self.addCleanup(pyblish.api.deregister_callback, name, callback)
        publisher.set_plugin(Optional.id, True)
        publisher.set_plugin(Optional.id, True)
        publisher.set_instance(instance.id, False)
        publisher.set_instance(instance.id, False)
        owner = threading.get_ident()
        self.assertEqual(events, [(Optional, True, False, owner), (instance, False, True, owner)])
        self.assertFalse(Optional.active)

    def test_reset_rediscovers_registered_plugins_without_touching_global_selection(self):
        class Additional(pyblish.api.ContextPlugin):
            order = 0

            def process(self, context):
                context.data["additional"] = True

        publisher = Publisher()
        self.addCleanup(publisher.close)
        pyblish.api.register_plugin(Additional)
        self.addCleanup(pyblish.api.deregister_plugin, Additional)
        publisher.reset()
        self.assertIn("Additional", {plugin.__name__ for plugin in publisher.plugins})
        publisher.start("publish")
        drain(publisher)
        self.assertTrue(publisher.context.data["additional"])

    def test_discovery_uses_the_official_host_and_plugin_path_registries(self):
        with tempfile.TemporaryDirectory() as directory:
            source = "import pyblish.api as api\n"
            for index, host in enumerate(("maya", "3dsmax", "houdini")):
                source += (
                    "class Host{0}(api.ContextPlugin):\n"
                    "    hosts = [{1!r}]\n"
                    "    order = 0\n"
                    "    def process(self, context):\n"
                    "        context.data.setdefault('selected_hosts', []).append({1!r})\n"
                ).format(index, host)
            Path(directory, "host_plugins.py").write_text(source, encoding="utf-8")
            pyblish.api.register_plugin_path(directory)
            try:
                for host in ("maya", "3dsmax", "houdini"):
                    with self.subTest(host=host):
                        pyblish.api.register_host(host)
                        publisher = Publisher()
                        try:
                            publisher.start("publish")
                            drain(publisher)
                            self.assertEqual(publisher.context.data["selected_hosts"], [host])
                        finally:
                            publisher.close()
                            pyblish.api.deregister_host(host)
            finally:
                pyblish.api.deregister_plugin_path(directory)


if __name__ == "__main__":
    unittest.main()
