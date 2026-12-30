# Pyblish AuroraView

A Pyblish publishing interface with a compact React Web UI, native Qt controls,
explicit background processing, and optional AI error assistance.

The neutral dark [interface](docs/interface.md) follows DCC-MCP Desktop's
palette and Pyblish's instance/plugin overview, terminal and bottom publish
controls. Plugin details and AI assistance open when needed.

This is an alpha implementation using **real `pyblish-base` plugins**. It is not
a replacement publishing engine and does not return simulated publish results.

## Use in a host

Install the wheel into the host's existing Python environment. Do not install a
second Qt binding into Maya. Importing the package has no host side effects.

```python
import pyblish.api
import pyblish_maya

pyblish_maya.setup()
pyblish.api.register_gui("pyblish_auroraview")
window = pyblish_maya.show()  # the existing host/menu entry selects the GUI
```

AuroraView follows the same GUI registration contract as Pyblish Lite and QML.
Host installation, registered plugin paths, Context/Instance objects and legacy
plugins remain in Pyblish. See [host integration](docs/hosts.md) for Maya, 3ds Max,
Houdini, GUI fallback and embedding in an existing Qt platform.

The current source needs Core's shared `HybridPanel`/Qt object bridge and the
[merged Qt dispatcher fix](https://github.com/try-auroraview/auroraview/pull/570)
for reliable worker-to-Qt calls. Until these are released together, use the
tested Core source build. An existing executor can be supplied with
`show(executor=host_executor)` when those shared Core components are available.
The GUI entry checks the loaded native Core before creating Qt objects. Both
the Python package and native module must report matching versions, at least
0.5.15. Replacing Python files around an older `.pyd` is not a supported install.
Python 3.7 requires a matching Core native build; PyPI's Python 3.8+ abi3 wheels
cannot be loaded into Maya's Python 3.7. Package dependencies alone do not certify
that native configuration. See [native acceptance](docs/acceptance.md).

For standalone use, install the optional `standalone` extra and run:

```sh
pyblish-auroraview --demo
```

The demo collects real files in a fresh temporary directory, intentionally fails
one review check, exposes a repair Action, fingerprints files concurrently, and
atomically writes `publish.json`. It never modifies your scene. Without `--demo`,
the UI uses your Pyblish discovery configuration. Example artifacts remain in the
temporary workspace for inspection.

## Existing Qt tools and long tasks

Pass `legacy_widget=your_widget` to borrow an existing tool into the native pane.
Its parent/layout is restored before panel deletion. Explicit property, method
and signal bindings are available through `window.panel.bind_qt_object(...)`.
Web and native fields use Core's shared Qt bridge in both directions.

To place the publisher inside an existing Qt layout, use
`show(parent=container, embedded=True)`, then add the returned widget to that
layout. Closing it releases the publisher and restores borrowed widgets while
the parent tool remains available. See the [real Maya showcase](docs/showcase.md)
for a reproducible Qt/Web, worker and lifecycle demonstration.

Ordinary plugins run on the host thread to preserve Maya/Qt and callback safety.
Migrate slow computation to `BackgroundInstancePlugin` or
`BackgroundContextPlugin`: `prepare` on the host, `compute` with detached JSON in
a bounded worker pool, `apply` on the host. See the runnable
[background plugin](examples/background_plugin.py), [legacy Qt example](examples/legacy_qt.py),
and [ownership contract](docs/architecture.md). A long legacy `process()` still
blocks the GUI; a sidecar cannot make live Qt/DCC objects thread-safe.

## Optional AI assistance

Configure credentials in the Python host environment, never in frontend code:

```text
PYBLISH_AV_AI_MODEL=<your model>
PYBLISH_AV_AI_KEY=<your provider key>
PYBLISH_AV_AI_URL=https://api.openai.com/v1
```

Select a failed plugin and choose **Analyse error**. The OpenAI-compatible Chat
Completions adapter sends a minimal, redacted error packet and the plugin's
available Action IDs. A returned repair can only invoke one of those Actions,
then revalidates. You may inject `show(provider=your_provider)` with an
`analyse(packet) -> {summary, cause, action_id}` implementation instead.

Automatic, single-attempt repair requires both `show(auto_repair=True)` and an
Action marked `auroraview_auto_repair = True`; call
`window.api.analyse(plugin_id, automatic=True)`. Manual plugin repairs work
without AI. Nothing is sent to a model unless analysis is requested. Provider
errors, unavailable Actions and stale plans are reported in the UI.

The same versioned JSON/tool contracts are intended for DCC-MCP registration and
CueMesh integration. A small `CueMeshHandoff` adapter submits durable analysis
runs; full conversation streaming and remote execution are future integration
work. See [integration boundaries](docs/architecture.md#ai-and-integrations).

## Develop

All tools use `vx`; task orchestration uses `vx just`. Set
`PUBLISHER_TEST_PYTHON` to an existing interpreter and `PUBLISHER_TEST_DEPS` to an
isolated dependency directory, then:

```sh
vx just deps
vx just web-install
vx just check
vx just package
```

Frontend source uses React, TypeScript, Zustand, Radix UI, Lucide and the
published `@auroraview/sdk`. Fonts and assets are bundled for offline use.
Generated bundles are ignored by Git but included in wheel/sdist builds. An
sdist can build a wheel without Node; frontend rebuilding is a maintainer task.
CI checks Python 3.7/3.11 semantics, real upstream host entry points and packaging
separately from native DCC acceptance. Test-only host packages are pinned to
source revisions; no DCC adapter or extra Qt binding is installed by the runtime.
Packages have not been published.

### CI validation scope

The shared CI scope planner runs on pull requests. Proven documentation-only
changes retain the Linux Python 3.11 source tests and the web, wheel and source
distribution checks; README changes still affect package metadata. Other
changes and main-branch pushes retain the full Windows, Linux and macOS
source-test matrix.

For full validation at any time, open **Actions > CI > Run workflow** and select
the branch. The shared planner also honors the `ci:full` and `ci:macos` labels
when configured and present at the start of a pull-request run; changing a
label alone does not trigger this workflow. These checks do not replace
[native host acceptance](docs/acceptance.md).

## License

Original code is MIT. Pyblish Base remains a separate LGPL dependency. See
[third-party notices](THIRD_PARTY_NOTICES.md).
