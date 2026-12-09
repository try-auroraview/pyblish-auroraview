# Acceptance status

Unit tests, package checks and actual GUI acceptance are separate gates.
Native acceptance is performed through the project's DCC-MCP development and
dcc-cua routes, never a mocked Maya scheduler or a browser-only preview.

## Standard Pyblish GUI compatibility

The source gate now includes 27 Python contracts, including the real pinned
`pyblish-maya`, `pyblish-houdini` and companion `pyblish-3dsmax` entry points.
They cover registry priority and QML/Lite fallback, parent/title compatibility,
registered host/plugin discovery, and Pyblish Base result/callback parity on
Python 3.7 and 3.11. DCC SDKs, Qt and the final renderer are test doubles in this
gate; Lite/QML are dispatch stand-ins. No additional DCC runtime dependency is
added to the application.

The native Maya results below predate this registration-entry change and remain
distinct evidence. A fresh Windows Maya 2026/Python 3.11.9/Qt 6.5.3/PySide6
development session additionally passed the real `pyblish_maya.show()` route
using companion pyblish-maya #82. It retained MayaWindow as parent, completed
the shipping Web UI handshake, collected the official Maya context metadata,
failed validation, ran the existing Action, revalidated and wrote a four-file
fingerprint manifest through the real Qt loop. Completion callbacks stayed on
the host thread; the scene remained unmodified. Closing and reopening produced
a fresh window/session and a new successful Web handshake.

This new check uses Core Python source 07699b1 (the merged #570 dispatcher fix)
and a reused development native binary reporting 0.5.11, rather than certifying
an installed released wheel. Exact binary hashes and raw receipts remain local.
Maya 2022 through the registered host entry, physical pointer interaction,
native Max/Houdini, real Lite/QML rendering and existing Qt-platform composition
remain tracked in [native follow-up #2](https://github.com/try-auroraview/pyblish-auroraview/issues/2).
Local discovery did not find Houdini. The package remains unpublished pending
the complete native acceptance matrix.

## Previously recorded native Maya acceptance

The phased fixture is `scripts/maya_acceptance.py`. It exposes bounded operations
for an attached development project. No test gateway or host startup code is
shipped in the application package. Keep the fixture module loaded between
phases; close active panels before reloading application code.

The required native matrix is Windows Maya 2022/Python 3.7/PySide2 and Maya
2026/Python 3.11/PySide6. It checks worker-first host dispatch, real Web assets and
RPC, parallel file tasks, host-only prepare/apply/callbacks, native/Web property
and signal updates, cooperative cancellation, close while busy, borrowed widget
restoration, panel reopen, and sidecar guardian recovery.

Results recorded on 2026-12-09:

| Check | Maya 2022 / Python 3.7.7 / PySide2 5.15.2 | Maya 2026 / Python 3.11.9 / PySide6 6.5.3 |
| --- | --- | --- |
| Real GUI host, worker-first Core dispatch | Passed | Passed |
| Bundled React UI and native bridge handshake | Passed | Passed |
| Collect, failed review, Action repair, revalidate, publish | Passed | Passed |
| 24 file instances, four concurrent workers, real manifest | Passed | Passed |
| prepare/apply, Pyblish callbacks and Qt slots on owner | Passed | Passed |
| Native Qt to Web signal and Web RPC to native property | Passed | Passed |
| 10 sidecar RPCs during compute and guardian restart recovery | Passed | Passed |
| Stop while four computations are in flight; no unapplied commits | Passed | Passed |
| Close with four pending tasks; bridge release and widget restore | Passed (~31 ms observed) | Passed (~78 ms observed) |
| Closed API rejects work; no late apply; reopen and publish again | Passed | Passed |

The native modules use Core 0.5.15, with the shared Python dispatcher from
[Core PR #570](https://github.com/try-auroraview/auroraview/pull/570). The real Rust
runtime supervisor uses the merged sidecarkit C ABI implementation. Runtime
endpoints were closed after testing and their child processes exited.

Separate local gates: 16 Python tests on Python 3.7 and 3.11, TypeScript/Vite
build, seven frontend tests, Python lint/grammar, wheel/sdist assets, and an
isolated wheel import/engine run on both Python versions. Core adds real Qt loop
tests for PySide6 6.5.3/current, plus 67 dispatcher/registration tests.

Physical mouse input is **not** counted as passed. DCC-CUA captured the real
panel and activated its exact native window, but rejected the final click
because another root window covered it (`TargetOccluded`, `input_sent=not_sent`).
That task was stopped without replaying input. Host/Web RPC and Qt signal tests
are independent of this pointer-input limitation.

No authenticated model endpoint or CueMesh agent was configured for this run.
AI request/response, stale-plan rejection, repair policy and HTTP transport were
tested with deterministic providers and a local HTTP fixture. This does not
certify model inference or a live CueMesh deployment. Native macOS/Linux WebView
behavior and other DCC hosts remain unverified; no packages were published.

Raw host logs, native binaries, machine paths and screenshots remain external
acceptance artifacts and are not committed to this public repository.

The [recorded showcase](showcase.md) repeats the complete publishing, Qt/Web,
cancellation, busy-close/reopen and sidecar recovery flow on Maya 2022/Python
3.7.7, using the neutral interface and Terminal. The native recording is 76.375
seconds, 1364 × 898, with 874 captured media
frames. Its capture provenance and finalization were verified, and the MP4
decoded without errors. The busy panel closed with four pending tasks in
approximately 16 ms; no late commits were accepted. AI remained unconfigured.
