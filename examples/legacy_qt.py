"""Embed a pre-existing Qt tool without rewriting its widgets."""


def show_with_legacy_widget(existing_widget, host_executor=None):
    import pyblish_auroraview

    window = pyblish_auroraview.show(legacy_widget=existing_widget, executor=host_executor)
    # Explicit property/method/signal allowlists; the widget is restored on close.
    window.panel.bind_qt_object(
        "legacy_tool", existing_widget, properties=["enabled"], methods=[], signals=[]
    )
    return window
