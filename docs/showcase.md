# Real Maya showcase

`scripts/showcase.py` presents the real publisher inside a stable native Qt
window. DCC-MCP invokes its bounded phases; dcc-cua records the exact window's
native pixels. This demonstrates application APIs and Qt signals, rather than
physical mouse input. It does not generate model responses or simulated results.

## Prepare the host

Build the Web assets with `vx just web-build`. Use the same native Core build,
dispatcher and isolated dependencies as [native acceptance](acceptance.md).
Attach this checkout through the Maya development tools and include the project
root and `src` on its project path. Keep the module loaded between calls; do not
reload the application while workers or a panel are active. Setup rejects a
publisher already loaded from another checkout.

Invoke `scripts.showcase:setup` on the Maya owner thread with these parameters:

| Parameter | Meaning |
| --- | --- |
| `dependencies` | Existing isolated directory with matching native Core and Pyblish dependencies |
| `dispatcher_source` | Shared Core Qt dispatcher candidate used by native acceptance |
| `executable` | Existing runtime executable accepted by Core's `SidecarProcess` |
| `count` | Number of real temporary source files; defaults to eight |
| `delay` | Cooperative worker delay; defaults to 0.16 seconds per chunk |

The returned `pid` and `hwnd` identify the outer recording window. It embeds the
publisher with `show(parent=holder, embedded=True)`, so closing and reopening the
publisher does not replace the recording target. Wait for
`scripts.showcase:status` to report `publisher.web_ready` before playing.

## Record the sequence

Create one dcc-cua task for the returned PID/HWND with native recording enabled
and a configured operator output root. Report its provider, runtime version and
binding, inspect an initial snapshot, then start live observation and recording
on that same connection. Invoke `scripts.showcase:play` through DCC-MCP and poll
`scripts.showcase:status`. The controller is bounded to 19 phases and 150 seconds.

The completed Maya 2022/Python 3.7.7 recording has these approximate chapters:

| Time | Actual operation |
| --- | --- |
| 00:01 | Native Qt edits update Web metadata through signals |
| 00:05 | Web form state and Core property RPC update native Qt fields |
| 00:09 | Collect files, fail review validation, inspect the error |
| 00:12 | Show AI as **NOT CONFIGURED**; plugin Actions remain available |
| 00:17 | Repair through a Pyblish Action and revalidate |
| 00:20 | Four workers fingerprint files; commit on the host thread; recover a terminated sidecar child |
| 00:36 | Cooperatively cancel in-flight computations |
| 00:42 | Close with four tasks pending; verify bridge release, widget restoration and no late commits |
| 00:47 | Reopen a fresh embedded publisher |
| 00:53 | Validate, repair and publish again, writing a real manifest |
| 01:07 | Inspect real output and repair history in Terminal |
| 01:11 | Show completed publishing and live Qt diagnostics |

The captions and counters read actual publisher state: owner thread, active
tasks, native Qt slots, UI timer heartbeats and sidecar recovery. Worker
`prepare`/`apply`, Pyblish callbacks and Qt slots remain on the owner thread;
only detached computation runs in the four-worker pool.

The host may emit `publisher.metadata` with the exposed `asset`, `comment` and
`version` fields. The Web form validates the whole patch, updates its state and
uses the same Qt property RPC as a visible form edit. Text is limited to 500
characters, version to integers from 1 to 9999, and edits are rejected while
publishing or stopping. `publisher.focus` selects a known plugin and optionally
scrolls to `section="assistant"`. `publisher.view` switches only between
`overview` and `terminal`. These events do not expose code execution.

When the controller stops, require `error=null` and
`publisher.publisher_status="published"`. Stop and finalize recording, then
stop the dcc-cua task on its owning connection. Verify the MP4 decodes, its
capture sidecar hash matches, and task cleanup reports no pending work or
issues. The tested output is H.264 at 1364 × 898 with variable frame timing;
requested capture FPS is not a guarantee of encoded frame cadence.

Finally invoke `scripts.showcase:finish` to close the owned panel, Qt stage and
runtime. Temporary published files remain available for inspection; no scene
content is modified. Keep recordings and raw receipts outside Git. AI inference,
CueMesh deployment and physical pointer input require their own acceptance.

For a live presentation with Buddy installed, run `dcc-buddy ensure --json` on the
interactive desktop before opening the recording task. Check for `running: true`.
An unavailable companion leaves the standard dcc-cua presentation active.
The exact-window video captures Maya's surface. Buddy renders its feedback in
a separate window.

## Publish a Maya model with Pyblish Starter

In a fresh Maya 2022 Python 3.7 host, add the checkouts of
[pyblish-maya](https://github.com/pyblish/pyblish-maya/tree/8b9d91a10b035c19368cbc361919440b6a60c024)
and [pyblish-starter](https://github.com/pyblish/pyblish-starter/tree/7d0ed4769737271685838c9d5348c22bc17e7506)
to the host Python path alongside this checkout, the built Web assets and Pyblish Base 1.8.12.

Call `scripts.maya_model_showcase.setup(workspace)` on the Maya thread with a new project directory.
It saves a working scene and opens a Maya model panel beside the real publisher. In DCC-MCP,
set `reload_before=false` for subsequent calls so the same publisher handles each step.

1. Run `validate()`. Both Starter validators detect that the case and lid form two roots. Use
   `terminal()` to read the original plug-in messages.
2. Run `repair()`. The Pyblish Action parents the lid, seats it and updates the publish set.
   Wait for `status()["publisher"] == "validated"`.
3. Run `publish()`. This recollects the repaired scene in a clean context because Starter's
   integrator requires every result in the current publish to have succeeded.
4. Wait for `published`, then call `result()` for the versioned Maya ASCII file and source
   mesh fingerprints. In a separate Maya process, open the exported file and compare
   `scripts.maya_case.fingerprint()` with `result()["geometry"]`. Finally call `finish()`
   in the presentation host.

The recorded equipment case has 27 meshes, 1,944 vertices, 1,350 faces and four materials.
The comparison covers DAG paths, rounded world-space vertex positions, polygon connectivity
and per-face shader assignments. The scene and published representation stay in the chosen project.
