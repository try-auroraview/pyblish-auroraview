# Ownership and extension contracts

The publishing engine depends on Pyblish's public APIs and Python's standard
library. Qt, Maya, WebView, network services and MCP are outer adapters. Package
import creates no windows, registers no GUI and imports no host SDK.

## Execution

The host Qt loop calls `Publisher.tick()` every 25 ms. Legacy plugins use
`pyblish.plugin.process` on that thread. Pyblish's public matching functions and
registered validation test control targets, families and disabled instances.
Collection happens before subsequent iteration so new instances are visible.
Optional selections are session-local; result identities remain original plugins.
Stop reasons from custom tests produce a blocked state. Pyblish's `published`
and `validated` callbacks report a completed attempt, including failure or a
blocked pipeline; success remains in the original results and UI status.
Cancellation emits neither completion callback. Instance selection is editable until extraction, and changing
it invalidates validation so the selected assets must be checked again.

The standard host/menu GUI registration and compatibility boundaries are in
[host integration](hosts.md). Qt window construction remains behind the shared
`show(parent=None)` export; host modules are test-only dependencies.

Legacy plugin calls yield between plugins/instances. One long legacy `process()`
still blocks the GUI. Do not move it blindly onto a worker. Migrate its expensive
parts explicitly to `BackgroundContextPlugin` or `BackgroundInstancePlugin`:

| Phase | Thread | Values |
| --- | --- | --- |
| `prepare` | Host | Read live context/instance, return JSON |
| `compute` | Worker | Detached JSON and `TaskReporter` only |
| `apply` | Host | Commit JSON result, use Qt/DCC APIs, emit signals |

Computation runs across instances with a maximum of 1–16 workers (default 4).
Results commit in discovery order, and the next plugin waits for the entire
current group. Progress is polled/throttled, logs retain 200 messages per result,
and history retains 1,000 results. Worker payloads/results are limited to 4 MiB.
Background result dictionaries and Pyblish callbacks are created on the host.

`compute` must not use Qt, DCC SDKs, live context, captured host objects or global
logging handlers. Use `task.log` and `task.progress`. CPU-bound pure Python still
shares the GIL; use GIL-releasing libraries or an explicitly managed process for
heavy CPU work. A sidecar does not make Maya/Qt objects thread-safe.

Stop is cooperative. No new prepare/apply occurs after acknowledgement. Close
discards unapplied results without blocking the GUI on worker joins. Plugins
must check cancellation and bound external IO. Cancellation cannot undo external
side effects already performed by compute or a legacy plugin.

## Qt and lifecycle

Core owns `HostRuntime`, `HybridPanel`, `QtObjectBridge`, native WebView,
`ResourceScope` and widget lifetime observation. This application composes them.
Only explicitly bound properties/methods/signals cross the bridge. The native
inspector and Web fields use the same Qt property and signal contract.

`show(executor=...)` accepts a host-provided executor. Borrowed executors remain
owned by the caller. Borrowed widgets return to their original parent/layout
before panel deletion. Closing stops the timer, disconnects API/Qt bindings,
cancels work and disposes the panel. Reopening creates a new session.

## AI and integrations

`Assistant` consumes a versioned `pyblish-auroraview.failure.v1` JSON packet:
bounded error summaries, plugin identity and allowed Action IDs. Local paths and
credential patterns are redacted. No scene, traceback or file contents are sent.
Redaction is a practical filter, not a guarantee for arbitrary plugin messages;
studios can inject a provider with their own disclosure policy.

An optional host-configured OpenAI-compatible adapter performs HTTP on a separate
worker. The Web UI receives no credentials. Returned text is displayed as plain
text. Only supplied Action IDs are accepted. Plans expire when publish state or
native metadata changes. Manual application executes the existing Pyblish Action
and revalidates. Automatic repair additionally requires `auto_repair=True` in the
host and `auroraview_auto_repair=True` on the Action. It is single-attempt; no
unbounded model/repair loop. Existing Actions remain available without AI.

`PublisherAPI.methods` is the closed callable map used by the Web UI. An owning
DCC-MCP adapter may register it with explicit tool schemas and instance binding;
this repository does not implement a second DCC registry or arbitrary-code tool.
For process isolation, expose selected methods through Core `RuntimeServer` and
manage a Core `SidecarProcess` supervisor backed by sidecarkit. Keep `apply` on
the host even when analysis runs externally.

`CueMeshHandoff` submits a minimal error packet to a configured agent's durable
session/run API and returns IDs. It does not execute CueMesh DCC plans. Full
streaming conversation UI, remote MCP tool registration, permission mapping and
durable run reconciliation remain integration work. These capabilities are not
claimed as shipped by this first publisher.
