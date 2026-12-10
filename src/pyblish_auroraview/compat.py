"""Check the loaded native runtime at the optional GUI boundary."""

import re

_MIN_CORE = (0, 5, 15)
_VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:[+.-].*)?$")


def _version(value):
    match = _VERSION.fullmatch(value) if isinstance(value, str) else None
    return tuple(int(part) for part in match.groups()) if match else None


def require_runtime():
    """Reject stale native modules before creating a Qt window or callbacks."""
    import auroraview
    from auroraview import _core

    native = getattr(_core, "__version__", None)
    package = getattr(auroraview, "__version__", None)
    version = _version(native)
    if version is None or version < _MIN_CORE or version != _version(package):
        raise RuntimeError(
            "AuroraView native Core 0.5.15 or newer must match its Python package "
            "(loaded native {!r}, Python {!r}). Install a matching AuroraView wheel "
            "for this host before opening the publisher.".format(native, package)
        )
