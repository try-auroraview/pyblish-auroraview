"""Incremental Pyblish runner. The host owns state and all result commits."""

import logging
import threading
import time
import traceback
from collections import deque
from concurrent.futures import ThreadPoolExecutor

import pyblish.api
import pyblish.logic
import pyblish.plugin

from .background import (
    BackgroundContextPlugin,
    BackgroundInstancePlugin,
    TaskReporter,
    compute,
    detached,
)

BACKGROUND = (BackgroundContextPlugin, BackgroundInstancePlugin)
BUSY = ("running", "stopping")


def stage(order):
    return (
        "collect"
        if order < 0.5
        else "validate"
        if order < 1.5
        else "extract"
        if order < 2.5
        else "integrate"
    )


class Publisher:
    """One owner-thread session, with at most ``workers`` detached computations.

    The Qt timer calls tick() once per event-loop turn. Legacy plugins yield
    between process() calls; their individual process() cannot be interrupted.
    Worker futures are read only after done(), never awaited on the host.
    """

    def __init__(self, plugins=None, context=None, targets=None, workers=4):
        if type(workers) is not int or not 1 <= workers <= 16:
            raise ValueError("workers must be an integer from 1 to 16")
        self.owner = threading.get_ident()
        self._discover_plugins = plugins is None
        self.plugins = sorted(
            list(pyblish.api.discover() if plugins is None else plugins),
            key=lambda plugin: plugin.order,
        )
        self.context = pyblish.api.Context() if context is None else context
        self.targets = list(targets) if targets else None
        self.workers = workers
        self.status = "idle"
        self.mode = None
        self.revision = 0
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="pyblish-compute")
        self._cancel = threading.Event()
        self._enabled = {p.id: bool(p.active) for p in self.plugins}
        self._done = set()
        self._latest = {}
        self._history = deque(maxlen=1000)
        self._pending = deque()
        self._iterator = iter(())
        self._group = deque()
        self._current = None
        self._state = {"nextOrder": None, "ordersWithError": set()}
        self._closed = False
        self._blocked = None
        self.message = "Ready to collect and validate"

    def _owner(self):
        if threading.get_ident() != self.owner:
            raise RuntimeError("Publisher state belongs to the host thread")
        if self._closed:
            raise RuntimeError("Publisher is closed")

    def _idle(self):
        self._owner()
        if self.status in BUSY:
            raise RuntimeError("Stop the current operation first")

    @staticmethod
    def _key(plugin, instance):
        return plugin.id, instance.id if instance is not None else None

    def _update_errors(self):
        self._state["ordersWithError"] = {
            r["plugin"].order for r in self._latest.values() if not r["success"]
        }

    def start(self, mode="validate"):
        self._idle()
        if mode not in ("validate", "publish"):
            raise ValueError("mode must be validate or publish")
        if self.status == "published":
            raise RuntimeError("Reset before starting another publish")
        if mode == "validate":
            for key in list(self._latest):
                if stage(self._latest[key]["plugin"].order) == "validate":
                    self._latest.pop(key)
                    self._done.discard(key)
        self._update_errors()
        self._cancel = threading.Event()
        self.mode = mode
        self.status = "running"
        self.message = "Validating" if mode == "validate" else "Publishing"
        selected = [
            p for p in self.plugins if self._enabled[p.id] and (mode == "publish" or p.order < 1.5)
        ]
        self._blocked = None
        self._iterator = self._iterate(selected)
        self._group.clear()
        self._current = None
        self.revision += 1

    def stop(self):
        self._owner()
        if self.status in BUSY:
            self._cancel.set()
            self.status = "stopping"
            self.message = "Stopping; waiting for workers to acknowledge cancellation"
            self.revision += 1

    def reset(self):
        self._idle()
        if self._discover_plugins:
            self.plugins = sorted(pyblish.api.discover(), key=lambda plugin: plugin.order)
            self._enabled = {p.id: bool(p.active) for p in self.plugins}
        self.context = pyblish.api.Context()
        self._done.clear()
        self._latest.clear()
        self._history.clear()
        self._state = {"nextOrder": None, "ordersWithError": set()}
        self.status = "idle"
        self.message = "Ready to collect and validate"
        self.revision += 1
        pyblish.api.emit("reset")

    def set_plugin(self, plugin_id, enabled):
        self._idle()
        plugin = self.plugin(plugin_id)
        if not plugin.optional:
            raise ValueError("Only optional plugins can be toggled")
        if self._done:
            raise RuntimeError("Reset before changing plugin selection")
        old_value = self._enabled[plugin_id]
        if old_value == bool(enabled):
            return
        self._enabled[plugin_id] = bool(enabled)
        self.revision += 1
        pyblish.api.emit(
            "pluginToggled", plugin=plugin, new_value=bool(enabled), old_value=old_value
        )

    def set_instance(self, instance_id, enabled):
        self._idle()
        if any(r["plugin"].order >= 1.5 for r in self._latest.values()):
            raise RuntimeError("Reset before changing an extracted publish selection")
        instance = next((i for i in self.context if i.id == instance_id), None)
        if instance is None:
            raise KeyError("Unknown instance")
        old_value = instance.data.get("publish", True)
        if old_value == bool(enabled):
            return
        instance.data["publish"] = bool(enabled)
        for key in list(self._latest):
            if stage(self._latest[key]["plugin"].order) == "validate":
                self._latest.pop(key)
                self._done.discard(key)
        self._update_errors()
        self.status = "collected"
        self.message = "Selection changed; validate again"
        self.revision += 1
        pyblish.api.emit(
            "instanceToggled", instance=instance, new_value=bool(enabled), old_value=old_value
        )

    def plugin(self, plugin_id):
        plugin = next((p for p in self.plugins if p.id == plugin_id), None)
        if plugin is None:
            raise KeyError("Unknown plugin")
        return plugin

    def _iterate(self, selected):
        # Keep matching and validation tests in Pyblish, without changing shared
        # plugin classes. Retain custom gate reasons to avoid false success.
        targets = self.targets or ["default"] + pyblish.api.registered_targets()
        test = pyblish.logic.registered_test()
        for plugin in pyblish.logic.plugins_by_targets(selected, targets):
            self._state["nextOrder"] = plugin.order
            reason = test(**self._state)
            if reason:
                self._blocked = str(reason)
                return
            if plugin.__instanceEnabled__:
                for instance in pyblish.logic.instances_by_plugin(self.context, plugin):
                    if instance.data.get("publish") is not False:
                        yield plugin, instance
            else:
                yield plugin, None

    def _next_pair(self):
        for plugin, instance in self._iterator:
            if self._key(plugin, instance) not in self._done:
                return plugin, instance
        return None

    def tick(self):
        self._owner()
        if self.status not in BUSY:
            return
        if self.status == "stopping":
            if all(item["future"].done() for item in self._pending):
                self._pending.clear()
                self.status = "cancelled"
                self.message = "Stopped; unapplied worker results discarded"
                self.revision += 1
            return
        if not self._group and not self._pending:
            pair = self._next_pair()
            if pair is None:
                self._finish()
                return
            plugin, instance = pair
            self._current = plugin
            if not issubclass(plugin, BACKGROUND):
                self._record(pyblish.plugin.process(plugin, self.context, instance))
                return
            self._group.append(pair)
            # Capture this plugin's eligible instances at its first yield.
            # Do not pull the next plugin until this complete group commits.
            if plugin.__instanceEnabled__:
                remaining = [
                    i
                    for i in pyblish.logic.instances_by_plugin(self.context, plugin)
                    if i.data.get("publish") is not False
                    and self._key(plugin, i) not in self._done
                    and i is not instance
                ]
                for _ in remaining:
                    self._group.append(next(self._iterator))
        # Commit in discovery order even if later workers complete first.
        if self._pending and self._pending[0]["future"].done():
            item = self._pending.popleft()
            value, error, _duration = item["future"].result()
            records = item["reporter"].snapshot()["logs"]
            if error is None:
                try:
                    self._invoke_apply(item, value, records)
                except Exception as apply_error:
                    error = apply_error
            self._record_background(item, error, records)
        while len(self._pending) < self.workers and self._group:
            pair = self._group.popleft()
            plugin, instance = pair
            runner = plugin()
            target = instance if instance is not None else self.context
            item = {
                "plugin": plugin,
                "instance": instance,
                "runner": runner,
                "started": time.monotonic(),
                "target": target,
            }
            try:
                # Bound workers retain classes and copied JSON, never target/runner.
                payload = detached(runner.prepare(target))
                reporter = TaskReporter(self._cancel)
                item["reporter"] = reporter
                item["future"] = self._pool.submit(compute, plugin, payload, reporter)
            except Exception as error:
                self._record_background(item, error, [])
            else:
                self._pending.append(item)

    @staticmethod
    def _invoke_apply(item, value, records):
        handler_records = []
        handler = pyblish.lib.MessageHandler(handler_records)
        try:
            with pyblish.plugin.logger(handler):
                item["runner"].apply(item["target"], value)
        finally:
            records.extend(
                {"level": r.levelname, "message": r.getMessage()} for r in handler_records
            )

    def _record_background(self, item, error, records):
        plugin, instance = item["plugin"], item["instance"]
        log_records = [
            logging.LogRecord(
                plugin.__name__, getattr(logging, r["level"], 20), "", 0, r["message"], (), None
            )
            for r in records
        ]
        result = {
            "success": error is None,
            "plugin": plugin,
            "instance": instance,
            "action": None,
            "error": error,
            "records": log_records,
            "duration": (time.monotonic() - item["started"]) * 1000,
            "progress": 1,
            "context": self.context,
        }
        if error is not None:
            # Pyblish's helper reads sys.exc_info(), which is empty after a
            # completed future. Preserve the worker traceback explicitly.
            error.formatted_traceback = "".join(
                traceback.format_exception(type(error), error, error.__traceback__)
            )
            frames = traceback.extract_tb(error.__traceback__)
            error.traceback = frames[-1] if frames else None
            pyblish.api.emit(
                "pluginFailed", plugin=plugin, context=self.context, instance=instance, error=error
            )
        self.context.data.setdefault("results", []).append(result)
        self._record(result)
        pyblish.api.emit("pluginProcessed", result=result)

    def _record(self, result, action=False):
        # Keep each result's root logging capture finite in long-lived DCCs.
        result["records"] = result.get("records", [])[-200:]
        history = self.context.data.get("results", [])
        if len(history) > 1000:
            del history[:-1000]
        self._history.append(result)
        if not action:
            key = self._key(result["plugin"], result["instance"])
            self._done.add(key)
            self._latest[key] = result
            self._update_errors()
        self.revision += 1

    def _finish(self):
        failed = any(not r["success"] for r in self._latest.values())
        self.status = (
            "failed" if failed else ("validated" if self.mode == "validate" else "published")
        )
        if self._blocked:
            self.status = "failed" if failed else "blocked"
            self.message = self._blocked
        elif not failed:
            self.message = "Validation passed" if self.mode == "validate" else "Publish complete"
        elif self.message in ("Validating", "Publishing"):
            self.message = "Resolve errors before continuing"
        self.revision += 1
        # Pyblish completion signals describe a finished attempt, including
        # failed/blocked attempts. Success remains in the original results.
        pyblish.api.emit(
            "published" if self.mode == "publish" else "validated", context=self.context
        )

    def available_actions(self, plugin_id):
        plugin = self.plugin(plugin_id)
        results = [r for r in self._latest.values() if r["plugin"] is plugin]
        failed = any(not r["success"] for r in results)
        return [
            {
                "id": a.id,
                "label": a.label or a.__name__,
                "automatic": bool(getattr(a, "auroraview_auto_repair", False)),
            }
            for a in plugin.actions
            if a.active
            and a.__type__ == "action"
            and (
                a.on == "all"
                or a.on == "notProcessed"
                and not results
                or a.on == "processed"
                and bool(results)
                or a.on == "failed"
                and failed
                or a.on == "succeeded"
                and results
                and not failed
            )
        ]

    def repair(self, plugin_id, action_id, automatic=False):
        self._idle()
        actions = self.available_actions(plugin_id)
        action = next((a for a in actions if a["id"] == action_id), None)
        if action is None or automatic and not action["automatic"]:
            raise ValueError("This action is unavailable for this repair policy")
        result = pyblish.plugin.process(self.plugin(plugin_id), self.context, action=action_id)
        self._record(result, action=True)
        self.start("validate")
        return {"success": result["success"], "revalidating": True}

    def snapshot(self):
        self._owner()
        results = list(self._latest.values())
        plugins = []
        for plugin in self.plugins:
            own = [r for r in results if r["plugin"] is plugin]
            running = plugin is self._current and self.status in BUSY
            state = (
                "failed"
                if any(not r["success"] for r in own)
                else "running"
                if running
                else "passed"
                if own
                else "pending"
            )
            plugins.append(
                {
                    "id": plugin.id,
                    "name": plugin.__name__,
                    "label": plugin.label or plugin.__name__,
                    "order": plugin.order,
                    "stage": stage(plugin.order),
                    "enabled": self._enabled[plugin.id],
                    "optional": plugin.optional,
                    "background": issubclass(plugin, BACKGROUND),
                    "status": state,
                    "duration": sum(r["duration"] for r in own),
                    "actions": self.available_actions(plugin.id),
                    "help": (plugin.__doc__ or "").strip()[:4000],
                }
            )
        details = []
        for result in self._history:
            error = result["error"]
            details.append(
                {
                    "plugin_id": result["plugin"].id,
                    "instance_id": result["instance"].id
                    if result["instance"] is not None
                    else None,
                    "success": result["success"],
                    "action": result.get("action"),
                    "current": self._latest.get(self._key(result["plugin"], result["instance"]))
                    is result,
                    "duration": result["duration"],
                    "error": str(error)[:4000] if error else None,
                    "traceback": "".join(
                        traceback.format_exception(type(error), error, error.__traceback__)
                    )[-12000:]
                    if error
                    else None,
                    "logs": [
                        {"level": r.levelname, "message": r.getMessage()[:2000]}
                        for r in result["records"][-200:]
                    ],
                }
            )
        return {
            "schema": "pyblish-auroraview.session.v1",
            "revision": self.revision,
            "status": self.status,
            "mode": self.mode,
            "message": self.message,
            "can_select_instances": self.status not in BUSY
            and not any(r["plugin"].order >= 1.5 for r in self._latest.values()),
            "plugins": plugins,
            "instances": [
                {
                    "id": i.id,
                    "label": i.data.get("label", i.name),
                    "name": i.name,
                    "family": i.data.get("family", "default"),
                    "publish": i.data.get("publish", True),
                }
                for i in self.context
            ],
            "results": details,
            "tasks": [
                {
                    "plugin_id": i["plugin"].id,
                    "instance_id": i["instance"].id if i["instance"] is not None else None,
                    **i["reporter"].snapshot(),
                }
                for i in self._pending
            ],
        }

    def close(self):
        if self._closed:
            return
        self._owner()
        self._cancel.set()
        self._closed = True
        self.status = "closed"
        for item in self._pending:
            item["future"].cancel()
        self._pending.clear()
        self._pool.shutdown(wait=False)
