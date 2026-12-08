# Pyblish AuroraView

Keep Python source compatible with Python 3.7. Package imports must not import
Qt or a DCC SDK, create windows, or alter Pyblish's global registries.
Use `vx` for tools and `vx just <recipe>` for task orchestration.

Legacy Pyblish plug-ins, result commits, callbacks, Qt objects, and DCC APIs
belong to the host thread. Only explicit background plug-ins may compute on
workers, using copied JSON data, cooperative cancellation, and host-thread
application of results. Keep queues, logs, and event histories bounded.

Core owns the host execution contract, WebView, Qt object bridge, and shared
widget lifecycle. Reuse those components; do not copy them into this project.
Expose closed, validated publisher RPC methods, never arbitrary code execution.

Keep runtime logs, binary builds, screenshots, generated Web bundles and caches
out of Git. Include prebuilt Web assets in wheel/sdist artifacts. Distinguish
unit/package checks from real Maya GUI acceptance. Do not publish packages
until the native acceptance matrix passes.

GitHub commits use loonghao <hal.long@outlook.com>, with concise English
Conventional Commits. Never change global Git identity.
