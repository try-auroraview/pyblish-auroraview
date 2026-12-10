"""Optional Qt composition; no Qt imports until a window is requested."""

import time

_windows = []


def show(
    parent=None,
    plugins=None,
    context=None,
    targets=None,
    workers=4,
    provider=None,
    auto_repair=False,
    legacy_widget=None,
    debug=False,
    executor=None,
    embedded=False,
):
    from auroraview.integration.qt.bridge import QtProperty
    from auroraview.integration.qt.lifetime import observe_widget_lifetime
    from auroraview.integration.qt.panel import HybridPanel
    from auroraview.runtime import HostRuntime, ResourceScope
    from auroraview.utils.thread_dispatcher.backends.qt import QtDispatcherBackend
    from qtpy.QtCore import Qt, QTimer
    from qtpy.QtGui import QGuiApplication
    from qtpy.QtWidgets import QApplication, QDialog, QFormLayout, QLabel, QLineEdit, QSpinBox

    from . import settings
    from .api import PublisherAPI
    from .assistant import Assistant, provider_from_environment
    from .engine import BUSY, Publisher

    app = QApplication.instance()
    if app is None:
        raise RuntimeError("Create QApplication first, or run python -m pyblish_auroraview")
    backend = QtDispatcherBackend()
    if not backend.is_main_thread():
        raise RuntimeError("Call show() on the application's Qt thread")
    from pathlib import Path

    assets = Path(__file__).parent / "web"
    if not (assets / "index.html").is_file():
        raise RuntimeError(
            "Web assets are missing. Build with vx just web-build, or install a wheel"
        )
    scope = ResourceScope()

    if embedded and parent is None:
        raise ValueError("An embedded publisher needs a parent widget")
    # Embedded Qt hosts may expose QApplication.instance() as a
    # QCoreApplication wrapper. Static Qt GUI APIs retain the correct type.
    screen = QGuiApplication.primaryScreen()
    if screen is None:
        raise RuntimeError("A graphical Qt screen is required to show the publisher")
    geometry = screen.availableGeometry()

    class Window(QDialog):
        def closeEvent(self, event):
            scope.close()
            super().closeEvent(event)

    window = Window(parent)
    window.setWindowFlags(Qt.Widget if embedded else Qt.Window)
    window.setAttribute(Qt.WA_DeleteOnClose)
    window.setObjectName("PyblishAuroraView")
    window.setWindowTitle(settings.WindowTitle)
    if not embedded:
        window.resize(int(geometry.width() * 0.90), int(geometry.height() * 0.88))
    window.setMinimumSize(min(880, geometry.width()), min(600, geometry.height()))
    from qtpy.QtWidgets import QVBoxLayout

    layout = QVBoxLayout(window)
    layout.setContentsMargins(0, 0, 0, 0)
    runtime = executor if executor is not None else HostRuntime(backend, timeout=10, capacity=64)
    publisher = Publisher(plugins, context, targets, workers)
    assistant = Assistant(
        publisher, provider if provider is not None else provider_from_environment(), auto_repair
    )
    if executor is None:
        scope.add(runtime.close)
    try:
        panel = HybridPanel(
            parent=window,
            orientation="horizontal",
            split_sizes=(185, 1050),
            asset_root=str(assets),
            debug=debug,
            executor=runtime,
        )
        scope.add(panel.dispose)
        layout.addWidget(panel.root)
        panel.qt_pane.setStyleSheet(
            "QWidget#AuroraViewNativeQtPane {background:#111112;color:#ececef;}"
            "QLineEdit,QSpinBox {background:#141415;color:#ececef;"
            "border:1px solid #303036;border-radius:4px;padding:5px;"
            "selection-background-color:#3b82f6;}"
            "QLabel {color:#8e8e93;font-size:9pt;}"
        )
        heading = QLabel("Qt inspector", panel.qt_pane)
        heading.setStyleSheet("font-weight:500;color:#ececef;padding:12px 0;font-size:10pt;")
        panel.qt_layout.addWidget(heading)
        form = QFormLayout()
        form.setHorizontalSpacing(8)
        form.setVerticalSpacing(12)
        asset = QLineEdit("Untitled", panel.qt_pane)
        comment = QLineEdit("", panel.qt_pane)
        version = QSpinBox(panel.qt_pane)
        version.setRange(1, 9999)
        for title, widget in (("Asset", asset), ("Comment", comment), ("Version", version)):
            form.addRow(title, widget)
        panel.qt_layout.addLayout(form)
        help_label = QLabel("Existing Qt controls.\nChanges sync with the Web UI.", panel.qt_pane)
        help_label.setWordWrap(True)
        panel.qt_layout.addWidget(help_label)
        panel.qt_layout.addStretch()
        window.metadata = {"asset": asset, "comment": comment, "version": version}

        def metadata_changed(*_args):
            publisher.revision += 1

        asset.textChanged.connect(metadata_changed)
        comment.textChanged.connect(metadata_changed)
        version.valueChanged.connect(metadata_changed)

        def set_metadata(widget, value, kind):
            publisher._idle()
            if kind == "value":
                if type(value) is not int or not 1 <= value <= 9999:
                    raise ValueError("Version must be an integer from 1 to 9999")
                widget.setValue(value)
            else:
                if not isinstance(value, str) or len(value) > 500:
                    raise ValueError("Metadata must be text with at most 500 characters")
                widget.setText(value)

        for name, widget in window.metadata.items():
            kind = "value" if name == "version" else "text"
            getter = widget.value if kind == "value" else widget.text
            panel.bridge.bind(
                name,
                widget,
                properties=[],
                methods=[],
                signals=["valueChanged" if kind == "value" else "textChanged"],
                property_bindings=[
                    QtProperty(
                        kind, getter, lambda value, w=widget, k=kind: set_metadata(w, value, k)
                    )
                ],
            )
        if legacy_widget is not None:
            original_parent = legacy_widget.parent()
            original_layout = original_parent.layout() if original_parent is not None else None
            original_index = original_layout.indexOf(legacy_widget) if original_layout else -1
            panel.add_qt_widget("legacy", legacy_widget, properties=[], methods=[], signals=[])

            def restore_legacy():
                panel.qt_layout.removeWidget(legacy_widget)
                legacy_widget.setParent(original_parent)
                if original_layout is not None:
                    if hasattr(original_layout, "insertWidget") and original_index >= 0:
                        original_layout.insertWidget(original_index, legacy_widget)
                    else:
                        original_layout.addWidget(legacy_widget)

            scope.add(restore_legacy)
        api = PublisherAPI(publisher, assistant, runtime)
        api.bind(panel.webview)
        scope.add(lambda: api.unbind(panel.webview))
        window.publisher = publisher
        window.assistant = assistant
        window.api = api
        window.panel = panel
        window.runtime = runtime
        window.scope = scope
        window.heartbeats = 0
        window.web_ready = False

        def ready():
            window.web_ready = True
            return {"ready": True}

        panel.webview.bind_call("publisher.ready", lambda: runtime.call(ready))
        scope.add(lambda: panel.webview.unbind_call("publisher.ready"))
        timer = QTimer(window)
        timer.setInterval(25)
        last_emit = [0.0]

        def tick():
            window.heartbeats += 1
            publisher.context.data["publish_metadata"] = {
                "asset": asset.text(),
                "comment": comment.text(),
                "version": version.value(),
            }
            publisher.tick()
            assistant.tick()
            busy = publisher.status in BUSY
            for widget in window.metadata.values():
                widget.setEnabled(not busy)
            now = time.monotonic()
            if now - last_emit[0] >= 0.1:
                last_emit[0] = now
                panel.webview.emit("publisher.changed", api.snapshot())

        timer.timeout.connect(tick)
        timer.start()
        scope.add(timer.stop)
        disconnect = observe_widget_lifetime(window, scope.close)
        scope.add(disconnect)
        _windows.append(window)
        scope.add(lambda: _windows.remove(window) if window in _windows else None)
        # Stop state mutations before tearing down bindings/native children.
        scope.add(assistant.close)
        scope.add(publisher.close)
        panel.webview.load_file(assets / "index.html")
        window.show()
        return window
    except Exception:
        publisher.close()
        assistant.close()
        scope.close()
        window.close()
        raise
