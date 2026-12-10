"""Pyblish GUI entry point. Importing this package has no host side effects."""

from . import settings

__version__ = "0.1.0"

__all__ = ["__version__", "settings", "show"]


def show(parent=None, **kwargs):
    """Open a publisher in an existing Qt/DCC application, or standalone."""
    from .compat import require_runtime

    require_runtime()
    from .window import show as show_window

    return show_window(parent=parent, **kwargs)
