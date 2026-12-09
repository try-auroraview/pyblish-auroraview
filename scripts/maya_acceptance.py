"""Reviewed, phased real-Maya acceptance. Invoke through Maya's dev tool route.

No private gateway, install, startup or renderer is implemented here. Configure
an isolated dependency directory and (optionally) a candidate Core dispatcher.
Keep this module loaded between phases so cancellation evidence is preserved.
"""

import importlib.util
import os
import sys
import threading
import time
from pathlib import Path

_state = globals().get("_state", {})


def configure(dependencies, dispatcher_source=None):
    sys.path.insert(0, str(Path(dependencies).resolve(strict=True)))
    from auroraview.runtime import HostRuntime
    from auroraview.utils.thread_dispatcher.backends.qt import QtDispatcherBackend

    backend = QtDispatcherBackend
    if dispatcher_source:
        # Test candidate shared Python code without replacing loaded native
        # libraries or modifying the host's existing registry/scheduler.
        name = "auroraview.utils.thread_dispatcher.backends._acceptance_qt"
        spec = importlib.util.spec_from_file_location(name, dispatcher_source)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        backend = module.QtDispatcherBackend
    _state["runtime"] = HostRuntime(backend(), timeout=10, capacity=64)
    _state["owner"] = threading.get_ident()
    _state["events"] = []
    _state["callback_results"] = []
    _state["worker_first"] = {"done": False}

    def worker_first():
        try:
            _state["worker_first"]["thread"] = _state["runtime"].call(threading.get_ident)
        except Exception as error:
            _state["worker_first"]["error"] = str(error)
        finally:
            _state["worker_first"]["done"] = True

    threading.Thread(target=worker_first, name="pyblish-worker-first", daemon=True).start()
    return environment()


def environment():
    import auroraview
    import pyblish.api
    import qtpy
    from maya import cmds

    return {
        "pid": os.getpid(),
        "thread": threading.get_ident(),
        "python": sys.version,
        "maya": str(cmds.about(version=True)),
        "batch": bool(cmds.about(batch=True)),
        "qt": qtpy.API_NAME,
        "core": auroraview.__version__,
        "pyblish": pyblish.__version__,
        "worker_first": _state.get("worker_first"),
    }


def dispatch_diagnostics():
    from qtpy.QtCore import QCoreApplication, QThread

    runtime = _state["runtime"]
    relay = runtime._backend._relay
    result = {
        "owner": threading.get_ident(),
        "app_thread": str(QCoreApplication.instance().thread()),
        "qt_current": str(QThread.currentThread()),
        "relay_thread": str(relay.thread()),
        "affinity": relay.thread() == QCoreApplication.instance().thread(),
        "closed": relay.closed,
        "pending": len(runtime._pending),
    }
    _state["dispatch_probe"] = {"owner": [], "worker": []}
    runtime._backend.run_deferred(
        lambda: _state["dispatch_probe"]["owner"].append(threading.get_ident())
    )

    def worker():
        runtime._backend.run_deferred(
            lambda: _state["dispatch_probe"]["worker"].append(threading.get_ident())
        )

    threading.Thread(target=worker, daemon=True).start()
    return result


def open_panel(count=24, delay=0.08, parent=None, embedded=False):
    import pyblish.api
    from maya import cmds
    from qtpy.QtCore import QObject, Signal, Slot
    from qtpy.QtWidgets import QLabel, QLineEdit, QVBoxLayout, QWidget

    from pyblish_auroraview import show
    from pyblish_auroraview.demo import plugins

    if _state.get("window") and not _state["window"].scope.closed:
        raise RuntimeError("Close the existing test panel first")
    owner = _state["owner"]
    original = QWidget()
    original.setObjectName("PyblishLegacyParent")
    original_layout = QVBoxLayout(original)
    legacy = QWidget(original)
    native_layout = QVBoxLayout(legacy)
    label = QLabel("Awaiting worker results", legacy)
    edit = QLineEdit("Legacy Qt project", legacy)
    native_layout.addWidget(label)
    native_layout.addWidget(edit)
    original_layout.addWidget(legacy)
    candidates = plugins(count=count, delay=delay)
    base = candidates[2]

    class Signals(QObject):
        applied = Signal(str)

        @Slot(str)
        def display(self, value):
            _state["events"].append(("qt_slot", threading.get_ident()))
            label.setText(value)

    bus = Signals()
    bus.applied.connect(bus.display)

    class HybridWork(base):
        label = "Fingerprint files & update legacy Qt"

        def prepare(self, instance):
            _state["events"].append(("prepare", threading.get_ident()))
            assert threading.get_ident() == owner
            assert not cmds.about(batch=True)
            assert isinstance(edit.text(), str)
            return super(HybridWork, self).prepare(instance)

        @staticmethod
        def compute(payload, task):
            value = base.compute(payload, task)
            value["worker_thread"] = threading.get_ident()
            return value

        def apply(self, instance, value):
            _state["events"].append(("compute", value["worker_thread"]))
            _state["events"].append(("apply", threading.get_ident()))
            assert threading.get_ident() == owner
            instance.data["maya_version"] = str(cmds.about(version=True))
            super(HybridWork, self).apply(instance, value)
            bus.applied.emit("Committed " + instance.name)

    candidates[2] = HybridWork

    def callback(result):
        if result["plugin"] in candidates:
            _state["events"].append(("callback", threading.get_ident()))
            _state["callback_results"].append(
                {
                    "success": result["success"],
                    "plugin": result["plugin"].__name__,
                    "duration": result["duration"],
                }
            )

    pyblish.api.register_callback("pluginProcessed", callback)
    win = show(
        plugins=candidates,
        workers=4,
        legacy_widget=legacy,
        executor=_state["runtime"],
        parent=parent,
        embedded=embedded,
    )
    win.scope.add(lambda: pyblish.api.deregister_callback("pluginProcessed", callback))
    win.panel.bind_qt_object(
        "legacy_input", edit, properties=["text"], methods=[], signals=["textChanged"]
    )
    _state.update(
        window=win,
        original=original,
        legacy=legacy,
        edit=edit,
        label=label,
        bus=bus,
        candidates=candidates,
        callback=callback,
        initial_heartbeats=win.heartbeats,
        original_delete_requested=False,
    )
    return {
        "pid": os.getpid(),
        "hwnd": int(win.winId()),
        "count": count,
        "owner": owner,
        "worker_first": _state["worker_first"],
    }


def status():
    win = _state.get("window")
    events = _state.get("events", [])
    roles = {
        role: sorted(set(tid for name, tid in events if name == role))
        for role in ("prepare", "compute", "apply", "callback", "qt_slot")
    }
    result = {
        "owner": _state.get("owner"),
        "worker_first": _state.get("worker_first"),
        "roles": roles,
        "event_count": len(events),
        "sidecar": _state.get("sidecar"),
        "close": _state.get("close"),
        "callbacks": len(_state.get("callback_results", [])),
        "dispatch_probe": _state.get("dispatch_probe"),
    }
    if win is not None:
        result["scope_closed"] = win.scope.closed
        result["publisher_status"] = win.publisher.status
        result["legacy_restored"] = _state["legacy"].parent() is _state["original"]
        if not win.scope.closed:
            result.update(
                heartbeats=win.heartbeats,
                web_ready=win.web_ready,
                tasks=len(win.publisher._pending),
                instances=len(win.publisher.context),
                message=win.publisher.message,
                native_text=_state["edit"].text(),
                version=win.metadata["version"].value(),
            )
            result["manifest"] = (
                str(Path(win.publisher.context.data["workspace"]) / "publish.json")
                if "workspace" in win.publisher.context.data
                else None
            )
    return result


def validate():
    _state["window"].api.start("validate")
    return status()


def repair():
    win = _state["window"]
    plugin = _state["candidates"][1]
    win.api.repair(plugin.id, win.publisher.available_actions(plugin.id)[0]["id"])
    return status()


def publish():
    win = _state["window"]
    _state["publish_start"] = time.monotonic()
    _state["initial_heartbeats"] = win.heartbeats
    win.api.start("publish")
    return status()


def native_signal():
    win = _state["window"]
    win.metadata["version"].setValue(37)
    _state["edit"].setText("Qt to Web signal")
    return status()


def web_signal():
    # A real browser RPC, using the same production SDK as the shipped UI.
    win = _state["window"]
    win.panel.webview.eval_js("""
      window.auroraview.call('qt.set_property', {
        object_id:'version', property:'value', value:73
      }).then(() => window.auroraview.call('qt.set_property', {
        object_id:'legacy_input', property:'text', value:'Web to Qt signal'
      }));
    """)
    return {"requested": True}


def stop():
    _state["window"].api.stop()
    return status()


def close_panel():
    win = _state["window"]
    before = len([event for event in _state["events"] if event[0] == "apply"])
    pending = len(win.publisher._pending)
    started = time.monotonic()
    win.close()
    _state["close"] = {
        "scope_closed": win.scope.closed,
        "bridge_disposed": win.panel.bridge._disposed,
        "applied_at_close": before,
        "time": time.monotonic(),
        "pending_at_close": pending,
        "close_seconds": time.monotonic() - started,
    }
    return status()


def assert_closed():
    state = status()
    win = _state["window"]
    assert win.scope.closed and win.publisher._closed and win.panel.bridge._disposed, state
    assert state["legacy_restored"], state
    applied = len([event for event in _state["events"] if event[0] == "apply"])
    assert applied == state["close"]["applied_at_close"], state
    try:
        win.api.snapshot()
    except RuntimeError:
        pass
    else:
        raise AssertionError("Closed panel still accepts publisher calls")
    return {"accepted": True, **state}


def accepted():
    state = status()
    owner = _state["owner"]
    assert state["worker_first"].get("thread") == owner, state
    for role in ("prepare", "apply", "callback", "qt_slot"):
        assert state["roles"][role] == [owner], (role, state)
    assert state["roles"]["compute"] and owner not in state["roles"]["compute"], state
    assert state["scope_closed"] and state["legacy_restored"], state
    assert state["close"]["bridge_disposed"], state
    assert (
        len([e for e in _state["events"] if e[0] == "apply"]) == state["close"]["applied_at_close"]
    )
    return {"accepted": True, **state}


def sidecar(executable):
    import signal

    from auroraview.runtime import RuntimeClient, RuntimeServer, SidecarProcess

    win = _state["window"]
    server = RuntimeServer(
        _state["runtime"],
        {
            "publisher.status": lambda: {
                "thread": threading.get_ident(),
                "status": win.publisher.status,
            },
        },
    )
    endpoint = server.start()
    process = SidecarProcess(executable, endpoint)
    relay = process.start()
    _state["server"] = server
    _state["process"] = process
    state = {"done": False, "calls": [], "errors": []}
    _state["sidecar"] = state

    def worker():
        client = RuntimeClient(relay)
        try:
            state["first_pid"] = client.call("runtime.sidecar_health")["sidecar_pid"]
            for _ in range(10):
                state["calls"].append(client.call("publisher.status", timeout=3))
            os.kill(state["first_pid"], signal.SIGTERM)
            deadline = time.monotonic() + 12
            while time.monotonic() < deadline:
                try:
                    health = client.call("runtime.sidecar_health", timeout=0.3)
                    if health["sidecar_pid"] != state["first_pid"]:
                        state["restarted_pid"] = health["sidecar_pid"]
                        break
                except (OSError, RuntimeError):
                    pass
                time.sleep(0.05)
            assert state.get("restarted_pid"), "Guardian failed to restart runtime"
            state["after_restart"] = client.call("publisher.status", timeout=3)
            assert state["after_restart"]["thread"] == _state["owner"]
            process.close()
            try:
                client.call("runtime.sidecar_health", timeout=0.2)
            except (OSError, RuntimeError):
                state["endpoint_closed"] = True
            else:
                raise AssertionError("Closed sidecar endpoint still available")
        except Exception as error:
            state["errors"].append(repr(error))
        finally:
            process.close()
            server.close()
            state["done"] = True

    threading.Thread(target=worker, name="pyblish-sidecar-test", daemon=True).start()
    return {"started": True}


def finish():
    win = _state.get("window")
    if win and not win.scope.closed:
        close_panel()
    runtime = _state.get("runtime")
    if runtime is not None:
        runtime.close()
    original = _state.get("original")
    if original is not None and not _state.get("original_delete_requested"):
        original.deleteLater()
        _state["original_delete_requested"] = True
    return {"closed": True}
