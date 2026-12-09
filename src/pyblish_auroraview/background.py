"""Explicit split-phase plug-ins; never send host objects to workers."""

import json
import threading
import time
from collections import deque

import pyblish.api


def detached(value):
    """Strict JSON copy: rejects QObject, DCC and Pyblish objects and NaN."""
    encoded = json.dumps(value, allow_nan=False, ensure_ascii=False)
    if len(encoded.encode("utf-8")) > 4 * 1024 * 1024:
        raise ValueError("Worker payload exceeds 4 MiB")
    return json.loads(encoded)


class TaskCancelled(Exception):
    """A cooperative worker acknowledged cancellation."""


class TaskReporter:
    """Thread-safe latest progress and bounded diagnostics, polled by the owner."""

    def __init__(self, cancel):
        self._cancel = cancel
        self._lock = threading.Lock()
        self._progress = 0.0
        self._message = ""
        self._logs = deque(maxlen=200)

    def check_cancelled(self):
        if self._cancel.is_set():
            raise TaskCancelled("Task cancelled")

    def sleep(self, seconds):
        if self._cancel.wait(seconds):
            self.check_cancelled()

    def progress(self, fraction, message=""):
        self.check_cancelled()
        fraction = float(fraction)
        if not 0 <= fraction <= 1:
            raise ValueError("Progress must be between zero and one")
        with self._lock:
            self._progress = fraction
            self._message = str(message)[:500]

    def log(self, message, level="INFO"):
        with self._lock:
            self._logs.append({"level": str(level)[:20], "message": str(message)[:2000]})

    def snapshot(self):
        with self._lock:
            return {"progress": self._progress, "message": self._message, "logs": list(self._logs)}


class BackgroundContextPlugin(pyblish.api.ContextPlugin):
    """prepare(context) -> JSON; compute(payload, task) -> JSON; apply(context, value).

    prepare/apply run on the owner. compute must be a staticmethod and use only
    its detached payload, reporter and thread-safe non-host libraries.
    Cancellation discards unapplied results; external IO cannot be rolled back.
    """

    def process(self, context):
        raise RuntimeError("Background plug-ins require the AuroraView publisher")

    def prepare(self, context):
        return {}

    @staticmethod
    def compute(payload, task):
        raise NotImplementedError

    def apply(self, context, value):
        raise NotImplementedError


class BackgroundInstancePlugin(pyblish.api.InstancePlugin):
    """Instance variant of the explicit prepare/compute/apply contract."""

    def process(self, instance):
        raise RuntimeError("Background plug-ins require the AuroraView publisher")

    def prepare(self, instance):
        return {}

    @staticmethod
    def compute(payload, task):
        raise NotImplementedError

    def apply(self, instance, value):
        raise NotImplementedError


def compute(plugin, payload, reporter):
    started = time.monotonic()
    try:
        reporter.check_cancelled()
        value = detached(plugin.compute(payload, reporter))
        reporter.check_cancelled()
        return value, None, (time.monotonic() - started) * 1000
    except Exception as error:
        return None, error, (time.monotonic() - started) * 1000
