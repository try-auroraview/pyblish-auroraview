"""Pyblish GUI entry point. Importing this package has no host side effects."""

__version__ = "0.1.0"


def show(parent=None, **kwargs):
    """Open a publisher in an existing Qt/DCC application, or standalone."""
    from .window import show as show_window

    return show_window(parent=parent, **kwargs)
