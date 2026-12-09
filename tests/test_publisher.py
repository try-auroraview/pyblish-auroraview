import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

import pyblish.api

from pyblish_auroraview.background import BackgroundInstancePlugin, TaskReporter, detached
from pyblish_auroraview.demo import plugins
from pyblish_auroraview.engine import BUSY, Publisher, stage


def drain(publisher, seconds=5, on_tick=None):
    deadline = time.monotonic() + seconds
    while publisher.status in BUSY and time.monotonic() < deadline:
        publisher.tick()
        if on_tick is not None:
            on_tick(publisher)
        time.sleep(0.001)
    if publisher.status in BUSY:
        raise AssertionError("Publisher did not settle")


class PublisherTests(unittest.TestCase):
    def setUp(self):
        self.owned = []
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(lambda: [p.close() for p in self.owned])

    def publisher(self, selected=None, **kwargs):
        instance = Publisher(
            plugins(self.temp.name, delay=0) if selected is None else selected, **kwargs
        )
        self.owned.append(instance)
        return instance

    def test_import_has_no_host_or_registry_side_effects(self):
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import sys; sys.path.insert(0, {!r}); import pyblish_auroraview; ".format(
                        str(Path(__file__).resolve().parent.parent / "src")
                    )
                    + "assert not any(k in sys.modules for k in "
                    "('qtpy', 'maya', 'pyblish.api', 'auroraview'))"
                ),
            ],
            env=dict(os.environ),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_real_files_validate_repair_publish_and_continue(self):
        p = self.publisher()
        p.start("publish")
        drain(p)
        self.assertEqual(p.status, "failed")
        self.assertFalse((Path(self.temp.name) / "publish.json").exists())
        validator = p.plugins[1]
        p.repair(validator.id, p.available_actions(validator.id)[0]["id"])
        drain(p)
        self.assertEqual(p.status, "validated")
        self.assertEqual(len(p.context), 8)  # collectors did not run twice
        self.assertFalse(any(r["current"] and not r["success"] for r in p.snapshot()["results"]))
        p.start("publish")
        drain(p)
        self.assertEqual(p.status, "published")
        manifest = json.loads((Path(self.temp.name) / "publish.json").read_text())
        self.assertEqual(len(manifest["assets"]), 8)
        self.assertTrue(all(len(i["sha256"]) == 64 for i in manifest["assets"]))
        json.dumps(p.snapshot(), allow_nan=False)

    def test_parallel_compute_ordered_owner_apply_and_callbacks(self):
        owner = threading.get_ident()
        prepared, computed, applied, events = [], [], [], []
        barrier = threading.Barrier(3)
        lock = threading.Lock()

        class Work(BackgroundInstancePlugin):
            order = 1

            def prepare(self, instance):
                prepared.append(threading.get_ident())
                return {"index": int(instance.name)}

            @staticmethod
            def compute(payload, task):
                with lock:
                    computed.append(threading.get_ident())
                barrier.wait(2)
                task.sleep((3 - payload["index"]) * 0.01)
                task.log("worker done")
                return payload

            def apply(self, instance, value):
                applied.append((int(instance.name), threading.get_ident()))
                instance.data["computed"] = value["index"]

        context = pyblish.api.Context()
        for index in range(3):
            context.create_instance(str(index))

        def callback(result):
            events.append((result, threading.get_ident()))

        pyblish.api.register_callback("pluginProcessed", callback)
        self.addCleanup(pyblish.api.deregister_callback, "pluginProcessed", callback)
        p = self.publisher([Work], context=context, workers=3)
        p.start()

        def inspect_progress(publisher):
            if applied and len(applied) < 3:
                self.assertEqual(publisher.snapshot()["plugins"][0]["status"], "running")

        drain(p, on_tick=inspect_progress)
        self.assertEqual(p.status, "validated")
        self.assertEqual(prepared, [owner] * 3)
        self.assertEqual(applied, [(i, owner) for i in range(3)])
        self.assertEqual(len(set(computed)), 3)
        self.assertNotIn(owner, computed)
        self.assertEqual([tid for _, tid in events], [owner] * 3)
        self.assertTrue(all(result["duration"] >= 10 for result, _ in events))
        self.assertTrue(
            all(result["records"][0].getMessage() == "worker done" for result, _ in events)
        )

    def test_cancellation_and_close_discard_late_results(self):
        started = threading.Event()
        applied = []

        class Work(BackgroundInstancePlugin):
            order = 1

            @staticmethod
            def compute(payload, task):
                started.set()
                task.sleep(0.5)
                return {}

            def apply(self, instance, value):
                applied.append(instance.name)

        for close in (False, True):
            context = pyblish.api.Context()
            context.create_instance("asset")
            started.clear()
            p = self.publisher([Work], context=context)
            p.start()
            p.tick()
            self.assertTrue(started.wait(1))
            if close:
                p.close()
            else:
                p.stop()
                drain(p)
                self.assertEqual(p.status, "cancelled")
            time.sleep(0.02)
            self.assertEqual(applied, [])

    def test_custom_gate_is_called_once_and_stops_entire_pipeline(self):
        calls = []
        processed = []

        class First(pyblish.api.ContextPlugin):
            order = 0

            def process(self, context):
                processed.append("first")

        class Later(First):
            order = 1

        def gate(**state):
            calls.append(state["nextOrder"])
            return "stop" if state["nextOrder"] == 0 else None

        original = pyblish.api.registered_test()
        pyblish.api.register_test(gate)
        self.addCleanup(pyblish.api.register_test, original)
        p = self.publisher([First, Later])
        p.start()
        drain(p)
        self.assertEqual(calls, [0])
        self.assertEqual(processed, [])
        self.assertEqual(p.status, "blocked")

    def test_optional_inactive_plugin_can_be_enabled_without_class_mutation(self):
        seen = []

        class Optional(pyblish.api.ContextPlugin):
            active = False
            optional = True
            order = 1

            def process(self, context):
                seen.append(self.__class__)

        p = self.publisher([Optional])
        p.set_plugin(Optional.id, True)
        p.start()
        drain(p)
        self.assertEqual(seen, [Optional])
        self.assertFalse(Optional.active)

    def test_instance_selection_invalidates_validation_and_excludes_publish(self):
        p = self.publisher()
        p.start()
        drain(p)
        p.set_instance(p.context[2].id, False)
        self.assertEqual(p.status, "collected")
        p.start()
        drain(p)
        self.assertEqual(p.status, "validated")
        p.start("publish")
        drain(p)
        self.assertEqual(p.status, "published")
        manifest = json.loads((Path(self.temp.name) / "publish.json").read_text())
        self.assertEqual(len(manifest["assets"]), 7)
        with self.assertRaises(RuntimeError):
            p.set_instance(p.context[0].id, False)

    def test_targets_families_disabled_instances_and_optional_selection(self):
        seen = []

        class Work(pyblish.api.InstancePlugin):
            order = 1
            families = ["model"]
            targets = ["studio"]
            optional = True

            def process(self, instance):
                seen.append(instance.name)

        context = pyblish.api.Context()
        for name, family, publish in (
            ("yes", "model", True),
            ("off", "model", False),
            ("other", "image", True),
        ):
            context.create_instance(name).data.update(family=family, publish=publish)
        p = self.publisher([Work], context=context, targets=["studio"])
        p.start()
        drain(p)
        self.assertEqual(seen, ["yes"])
        q = self.publisher([Work], targets=["default"])
        q.set_plugin(Work.id, False)
        self.assertTrue(Work.active)  # no global class mutation
        q.start()
        drain(q)
        self.assertEqual(len(q.context.data.get("results", [])), 0)

    def test_background_payload_rejects_host_objects_and_apply_errors_are_results(self):
        context = pyblish.api.Context()
        context.create_instance("asset")

        class Invalid(BackgroundInstancePlugin):
            order = 1

            def prepare(self, instance):
                return {"host_object": object()}

        p = self.publisher([Invalid], context=context)
        p.start()
        drain(p)
        self.assertEqual(p.status, "failed")
        self.assertIn("not JSON serializable", p.snapshot()["results"][0]["error"])

        class ApplyError(BackgroundInstancePlugin):
            order = 1

            @staticmethod
            def compute(payload, task):
                return {}

            def apply(self, instance, value):
                raise RuntimeError("owner failed")

        q = self.publisher([ApplyError], context=context)
        q.start()
        drain(q)
        self.assertEqual(q.status, "failed")
        self.assertIn("owner failed", q.snapshot()["results"][0]["error"])

    def test_worker_cannot_mutate_publisher_and_reporter_is_bounded(self):
        p = self.publisher([])
        errors = []

        def worker():
            try:
                p.start()
            except RuntimeError as error:
                errors.append(error)

        thread = threading.Thread(target=worker)
        thread.start()
        thread.join(1)
        self.assertEqual(len(errors), 1)
        reporter = TaskReporter(threading.Event())
        for index in range(1000):
            reporter.log(str(index))
        self.assertEqual(len(reporter.snapshot()["logs"]), 200)
        for value in (float("nan"), object()):
            with self.assertRaises((TypeError, ValueError)):
                detached(value)
        self.assertEqual(
            [stage(n) for n in (0, 1, 2, 3)], ["collect", "validate", "extract", "integrate"]
        )
