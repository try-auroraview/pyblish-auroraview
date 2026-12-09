# Use AuroraView as a Pyblish GUI

AuroraView implements the same importable `show(parent=None)` GUI boundary as
Pyblish Lite and QML. The official host integration keeps responsibility for
its menu, host registration and plugin paths. Pyblish keeps discovery,
Context/Instance objects, matching, Actions, result dictionaries and callbacks.
Importing AuroraView does not select a GUI, install a host adapter or import Qt.

## Maya

Keep the existing `pyblish-maya` installation and startup configuration:

```python
import pyblish.api
import pyblish_maya

pyblish_maya.setup()
pyblish.api.register_gui("pyblish_auroraview")
window = pyblish_maya.show()
```

The existing File menu calls the same host entry. Maya supplies its native
parent widget to the selected GUI. A test fixture can use `setup(menu=False)`
to avoid adding a menu.

Qt6 hosts such as Maya 2026 need [pyblish-maya PR #82](https://github.com/pyblish/pyblish-maya/pull/82)
or a version containing that change. The existing vendored Qt adapter supports
Qt4/Qt5; the companion fix selects the PySide6 runtime reported by Maya while
keeping the same GUI entry. It does not install a second Qt binding.

## Houdini

Keep the existing `pyblish-houdini` setup and shelf entry:

```python
import pyblish.api
import pyblish_houdini

pyblish_houdini.setup()
pyblish.api.register_gui("pyblish_auroraview")
window = pyblish_houdini.show()
```

The official entry invokes the registered GUI without a parent argument.
AuroraView uses the host's existing Qt application and event loop.

## 3ds Max

Use [pyblish-3dsmax PR #2](https://github.com/pyblish/pyblish-3dsmax/pull/2)
or a version containing that change:

```python
import pyblish.api
from pyblish_3dsmax import app

pyblish.api.register_gui("pyblish_auroraview")
window = app.setup()
```

The existing menu calls `setup()`. The companion change preserves already
registered GUIs, retains Lite as the unconfigured default, and returns the
selected window. AuroraView also exposes `settings.WindowTitle` for older Max
launchers that expect Lite's title setting.

An unpatched Max integration unconditionally registers Lite during `setup()`.
It will therefore override a previously registered GUI. Until updated, explicit
startup can register the host/plugins and call the original `show` separately:

```python
app.register_host()
app.register_plugins()
pyblish.api.register_gui("pyblish_auroraview")
app.show(app.get_main_widget())
```

This workaround does not repair the old menu's `setup()` behavior.

## Switch GUIs

The official integrations prefer the last registered, importable GUI. Register
the desired GUI explicitly; AuroraView does not reorder the registry on import.

```python
pyblish.api.register_gui("pyblish_lite")
pyblish.api.register_gui("pyblish_qml")
pyblish.api.register_gui("pyblish_auroraview")

# The next host.show() selects QML again.
pyblish.api.deregister_gui("pyblish_auroraview")
```

Close the previous window before opening another GUI. Each GUI owns its own
publishing session; switching the registry does not transfer a live Context or
work in flight. Registered studio plugins and host configuration are shared.

## Existing Qt platforms

An owning Qt application can use its existing Pyblish host/plugin registrations
and compose the same GUI directly:

```python
import pyblish_auroraview

window = pyblish_auroraview.show(parent=main_window)
```

For a layout, use `show(parent=container, embedded=True)` and add the returned
widget to that layout. The platform owns QApplication and its event loop.
Explicit `plugins`, `context` and `targets` remain available for composition;
the normal host entry discovers the existing Pyblish registrations.

## Execution and verification

Legacy plugins continue through `pyblish.plugin.process` on the owner thread.
Opt-in background plugin types are an extension; existing plugins do not need
to inherit from them. Reset rediscovers registered plugins for a discovery-owned
session. Optional selections do not mutate global plugin classes.

`published` and `validated` mean that the corresponding attempt finished,
including failures. Inspect `context.data["results"]` for success. Cancellation
does not emit a completed-attempt signal. Selection changes emit the established
`pluginToggled`/`instanceToggled` callbacks with original objects and old/new values.

The Python gate runs real pinned Maya, Houdini and Max host packages against the
real AuroraView GUI export, doubling only DCC/Qt dependencies and the final
renderer. Lite and QML are dispatch stand-ins in this source gate. It verifies
selection/fallback, parent identity and host/plugin registration; it does not
certify the three real rendered GUIs. Separate tests compare legacy result and
callback traces with Pyblish Base 1.8.12 and exercise host/family/target matching.

See [acceptance status](acceptance.md) for the separately recorded native matrix.
