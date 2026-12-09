"""Real Maya showcase controller. DCC-MCP drives; dcc-cua records native pixels.

The stable outer Qt window survives publisher close/reopen. All displayed
diagnostics come from the live publisher and the existing native acceptance
fixture. No model output, cursor input or success result is synthesized.
"""

import importlib
import sys
import threading
import time
from pathlib import Path

acceptance = importlib.import_module("scripts.maya_acceptance")

_state = globals().get("_state", {})


def setup(dependencies, dispatcher_source, executable, count=8, delay=0.16):
    from qtpy.QtCore import Qt, QTimer
    from qtpy.QtWidgets import QApplication, QLabel, QStackedWidget, QVBoxLayout, QWidget

    if _state.get("stage") and not _state.get("finished"):
        raise RuntimeError("Finish the current showcase before setting up another")
    spec = importlib.util.find_spec("pyblish_auroraview")
    expected = Path(__file__).resolve().parent.parent / "src"
    if spec and spec.origin and expected not in Path(spec.origin).resolve().parents:
        raise RuntimeError("Publisher belongs to another checkout; use a separate Maya host")
    acceptance.configure(dependencies, dispatcher_source)
    _state.clear()

    class Stage(QWidget):
        def closeEvent(self, event):
            _cleanup()
            super().closeEvent(event)

    stage = Stage()
    stage.setWindowTitle("Pyblish AuroraView · Maya Showcase")
    stage.setObjectName("PyblishAuroraViewShowcase")
    stage.setAttribute(Qt.WA_DeleteOnClose)
    stage.setAttribute(Qt.WA_ShowWithoutActivating)
    stage.setStyleSheet("QWidget#PyblishAuroraViewShowcase {background:#141415;}")
    geometry = QApplication.instance().primaryScreen().availableGeometry()
    stage.resize(int(geometry.width() * 0.93), int(geometry.height() * 0.90))
    layout = QVBoxLayout(stage)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)
    cue = QLabel("PYBLISH AURORAVIEW  /  REAL MAYA SHOWCASE", stage)
    cue.setStyleSheet(
        "background:#1a1a1d;color:#ececef;padding:10px 16px;font-size:13px;font-weight:500;"
    )
    layout.addWidget(cue)
    stack = QStackedWidget(stage)
    holder = QWidget(stack)
    body = QVBoxLayout(holder)
    body.setContentsMargins(0, 0, 0, 0)
    stack.addWidget(holder)
    closed = QLabel("Publisher lifecycle", stack)
    closed.setWordWrap(True)
    closed.setAlignment(Qt.AlignCenter)
    closed.setStyleSheet("background:#141415;color:#ececef;font-size:22px;padding:48px;")
    stack.addWidget(closed)
    layout.addWidget(stack, 1)
    metrics = QLabel(stage)
    metrics.setStyleSheet("background:#111112;color:#8e8e93;font-size:11px;padding:10px 16px;")
    layout.addWidget(metrics)
    disclosure = QLabel("DCC-MCP driven · dcc-cua native recording · AI: NOT CONFIGURED", stage)
    disclosure.setStyleSheet("background:#111112;color:#8e8e93;font-size:10px;padding:5px 16px;")
    layout.addWidget(disclosure)
    _state.update(
        stage=stage,
        holder=holder,
        body=body,
        stack=stack,
        cue=cue,
        closed_label=closed,
        metrics=metrics,
        disclosure=disclosure,
        executable=executable,
        count=count,
        delay=delay,
        finished=False,
        stage_ticks=0,
        index=-1,
        plan=[],
        journal=[],
        error=None,
        running=False,
    )
    timer = QTimer(stage)
    timer.setInterval(100)
    timer.timeout.connect(_tick)
    _state["timer"] = timer
    polish()
    timer.start()
    stage.show()
    _open()
    return status()


def polish():
    """Keep live diagnostic captions legible in a 1920 px native recording."""
    _state["cue"].setStyleSheet(
        "background:#1a1a1d;color:#ececef;padding:12px 16px;font-size:22px;font-weight:500;"
    )
    _state["metrics"].setStyleSheet(
        "background:#111112;color:#8e8e93;font-size:17px;padding:10px 16px;"
    )
    # Existing preflight stages predate this retained reference.
    disclosure = _state.get("disclosure")
    if disclosure is None:
        disclosure = _state["stage"].layout().itemAt(3).widget()
        _state["disclosure"] = disclosure
    disclosure.setStyleSheet("background:#111112;color:#8e8e93;font-size:16px;padding:7px 16px;")
    return {"updated": True}


def _open():
    acceptance.open_panel(
        count=_state["count"], delay=_state["delay"], parent=_state["holder"], embedded=True
    )
    win = acceptance._state["window"]
    _state["body"].addWidget(win)
    _state["stack"].setCurrentIndex(0)


def _focus(index, section=None):
    win = acceptance._state["window"]
    payload = {"plugin_id": acceptance._state["candidates"][index].id}
    if section:
        payload["section"] = section
    win.panel.webview.emit("publisher.focus", payload)


def _native_metadata():
    win = acceptance._state["window"]
    win.metadata["asset"].setText("OBS-042 / Antenna")
    win.metadata["comment"].setText("Native Qt signals to Web")
    win.metadata["version"].setValue(12)


def _web_metadata():
    win = acceptance._state["window"]
    win.panel.webview.emit("publisher.metadata", {"comment": "Web RPC to native Qt", "version": 13})


def _start_publish(restart=False):
    _focus(2)
    acceptance.publish()
    if restart:
        acceptance.sidecar(_state["executable"])


def _reset():
    win = acceptance._state["window"]
    win.panel.webview.emit("publisher.view", {"view": "overview"})
    win.api.reset()
    win.api.start("validate")


def _terminal():
    acceptance._state["window"].panel.webview.emit("publisher.view", {"view": "terminal"})


def _close_busy():
    win = acceptance._state["window"]
    if not win.publisher._pending:
        raise RuntimeError("Busy-close showcase needs in-flight computations")
    acceptance.close_panel()
    result = acceptance._state["close"]
    _state["closed_label"].setText(
        "Publisher closed while {} tasks were running\n\n"
        "Qt bridge released · legacy widget restored\n"
        "Close completed in {:.0f} ms\n\nChecking for late commits…".format(
            result["pending_at_close"], result["close_seconds"] * 1000
        )
    )
    _state["stack"].setCurrentIndex(1)


def _verify_close():
    result = acceptance.assert_closed()
    assert result["accepted"]
    _state["closed_label"].setText(
        "CLEANUP VERIFIED\n\nNo late result commits\n"
        "Borrowed Qt widget restored\nClosed publisher rejects new work"
    )


def _is_status(value):
    return acceptance._state["window"].publisher.status == value


def play():
    if _state.get("running"):
        raise RuntimeError("Showcase is already running")
    if not acceptance._state["window"].web_ready:
        raise RuntimeError("Wait for the real WebView bridge before playing")
    # Each entry runs once, waits for actual state, then holds for readability.
    _state["plan"] = [
        ("01 / Native Qt signals → Web", _native_metadata, lambda: True, 3.5),
        ("02 / Web RPC → native Qt", _web_metadata, lambda: True, 3.5),
        (
            "03 / Collect and validate real source assets",
            acceptance.validate,
            lambda: _is_status("failed"),
            2.0,
        ),
        (
            "04 / Inspect failure · AI remains unconfigured",
            lambda: _focus(1, "assistant"),
            lambda: True,
            5.0,
        ),
        (
            "05 / Plugin Action repair → automatic revalidation",
            acceptance.repair,
            lambda: _is_status("validated"),
            2.5,
        ),
        (
            "06 / Four workers · host-thread commits · sidecar restart",
            lambda: _start_publish(True),
            lambda: _is_status("published") and acceptance._state["sidecar"]["done"],
            4.0,
        ),
        ("07 / Prepare another real publish", _reset, lambda: _is_status("failed"), 0.5),
        (
            "07 / Revalidate repaired assets",
            acceptance.repair,
            lambda: _is_status("validated"),
            0.5,
        ),
        ("07 / Start parallel work", _start_publish, lambda: True, 1.7),
        ("07 / Cooperative cancellation", acceptance.stop, lambda: _is_status("cancelled"), 3.5),
        ("08 / Start work before closing the panel", _start_publish, lambda: True, 1.7),
        ("08 / Close while four tasks are in flight", _close_busy, lambda: True, 1.5),
        ("08 / Verify teardown and no late commits", _verify_close, lambda: True, 3.0),
        (
            "09 / Reopen a fresh embedded publisher",
            _open,
            lambda: acceptance._state["window"].web_ready,
            2.5,
        ),
        (
            "09 / Collect and validate after reopening",
            acceptance.validate,
            lambda: _is_status("failed"),
            0.5,
        ),
        ("09 / Repair and revalidate", acceptance.repair, lambda: _is_status("validated"), 0.5),
        (
            "10 / Publish again after lifecycle cleanup",
            _start_publish,
            lambda: _is_status("published"),
            4.0,
        ),
        (
            "10 / Terminal · real plugin output and repair history",
            _terminal,
            lambda: True,
            4.0,
        ),
        (
            "COMPLETE / Real files published · Qt responsive · AI not configured",
            lambda: _focus(3),
            lambda: True,
            4.0,
        ),
    ]
    _state.update(
        index=-1,
        running=True,
        started=time.monotonic(),
        phase_started=0.0,
        ready_at=None,
        error=None,
        journal=[],
    )
    return {"started": True, "phases": len(_state["plan"]), "max_seconds": 150}


def _tick():
    if _state.get("finished"):
        return
    _state["stage_ticks"] += 1
    win = acceptance._state.get("window")
    if win is None:
        return
    sidecar = acceptance._state.get("sidecar")
    health = (
        "RESTART VERIFIED"
        if sidecar
        and sidecar.get("restarted_pid")
        and sidecar.get("after_restart")
        and not sidecar["errors"]
        else "checking"
        if sidecar and not sidecar["done"]
        else "not started"
    )
    slots = sum(1 for event in acceptance._state.get("events", []) if event[0] == "qt_slot")
    _state["metrics"].setText(
        "MAYA {}  /  PYTHON {}  |  OWNER {}  |  ACTIVE TASKS {} / 4  |  "
        "QT SLOTS {}  |  UI TICKS {}  |  SIDECAR {}".format(
            acceptance.environment()["maya"],
            sys.version.split()[0],
            threading.get_ident(),
            len(win.publisher._pending),
            slots,
            _state["stage_ticks"],
            health,
        )
    )
    if not _state.get("running"):
        return
    now = time.monotonic()
    try:
        if now - _state["started"] > 150:
            raise RuntimeError("Showcase exceeded its bounded duration")
        index = _state["index"]
        if index < 0:
            _enter(0)
            return
        label, _action, ready, hold = _state["plan"][index]
        if now - _state["phase_started"] > 30:
            raise RuntimeError("Phase did not settle: " + label)
        if ready():
            if _state["ready_at"] is None:
                _state["ready_at"] = now
            if now - _state["ready_at"] >= hold:
                if index + 1 == len(_state["plan"]):
                    _state["running"] = False
                    _state["elapsed"] = now - _state["started"]
                else:
                    _enter(index + 1)
    except Exception as error:
        _state.update(running=False, error=str(error))
        _state["cue"].setText("SHOWCASE STOPPED / " + str(error))


def _enter(index):
    label, action, _ready, _hold = _state["plan"][index]
    _state.update(index=index, phase_started=time.monotonic(), ready_at=None)
    _state["cue"].setText(label)
    _state["journal"].append(
        {"phase": index, "label": label, "elapsed": time.monotonic() - _state["started"]}
    )
    action()


def status():
    result = {
        "pid": __import__("os").getpid(),
        "hwnd": int(_state["stage"].winId()),
        "running": _state.get("running"),
        "phase": _state.get("index"),
        "error": _state.get("error"),
        "elapsed": _state.get("elapsed"),
        "stage_ticks": _state.get("stage_ticks"),
        "journal": _state.get("journal", []),
    }
    result["publisher"] = acceptance.status()
    return result


def _cleanup():
    if _state.get("finished"):
        return
    _state.update(finished=True, running=False)
    _state["timer"].stop()
    acceptance.finish()


def finish():
    result = status()
    _cleanup()
    _state["stage"].close()
    return {"closed": True, "showcase": result}
