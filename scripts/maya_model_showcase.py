"""Real Maya model viewport beside the shipping publisher. Use a fresh demo host."""

import json
import os

_state = globals().get("_state", {})


def preflight():
    import sys

    from maya import cmds

    return {
        "pid": os.getpid(),
        "version": sys.version,
        "modified": cmds.file(query=True, modified=True),
        "scene": cmds.file(query=True, sceneName=True),
        "assemblies": cmds.ls(assemblies=True),
    }


def setup(workspace):
    from maya import OpenMayaUI, cmds
    from PySide2 import QtWidgets
    from shiboken2 import getCppPointer, wrapInstance

    from pyblish_auroraview import show
    from scripts import maya_case

    if _state or set(preflight()["assemblies"]) != {"front", "top", "side", "persp"}:
        raise RuntimeError("Start the model showcase in an empty demo host")
    scene = maya_case.build(workspace)
    candidates = maya_case.plugins()
    name = cmds.window(title="FieldCase   |   Maya 2022   /   Pyblish", widthHeight=(1660, 810))
    pane = cmds.paneLayout(configuration="vertical2")
    panel = cmds.modelPanel(label="FieldCase", menuBarVisible=True, parent=pane)
    right = cmds.formLayout(parent=pane)
    cmds.paneLayout(pane, edit=True, paneSize=[(1, 43, 100), (2, 57, 100)])
    cam = cmds.camera(name="FieldCaseCamera")[0]
    cmds.viewPlace(cam, eyePoint=(10, 8.0, 14.7), lookAt=(0, 2.25, 0))
    cmds.modelPanel(panel, edit=True, camera=cam)
    cmds.modelEditor(
        panel,
        edit=True,
        displayAppearance="smoothShaded",
        displayTextures=True,
        grid=True,
        headsUpDisplay=False,
        cameras=False,
        selectionHiliteDisplay=False,
    )
    cmds.showWindow(name)
    form = OpenMayaUI.MQtUtil.findLayout(right)
    holder = wrapInstance(int(form), QtWidgets.QWidget)
    win = show(parent=holder, plugins=candidates, embedded=True)
    win.setMinimumSize(480, 430)
    win.panel.qt_pane.hide()
    widget = OpenMayaUI.MQtUtil.addWidgetToMayaLayout(int(getCppPointer(win)[0]), int(form))
    cmds.formLayout(
        right,
        edit=True,
        attachForm=[(widget, edge, 0) for edge in ("top", "left", "right", "bottom")],
    )
    win.show()
    win.metadata["asset"].setText(maya_case.ASSET)
    win.metadata["comment"].setText("Maya ASCII / equipment case")
    window = wrapInstance(int(OpenMayaUI.MQtUtil.findWindow(name)), QtWidgets.QWidget)
    _state.update(
        win=win,
        stage=name,
        hwnd=int(window.winId()),
        panel=panel,
        camera=cam,
        workspace=scene.parent,
        candidates=candidates,
    )
    return status()


def status():
    from maya import cmds

    win = _state["win"]
    return {
        "pid": os.getpid(),
        "hwnd": _state["hwnd"],
        "ready": win.web_ready,
        "publisher": win.publisher.status,
        "members": cmds.sets("FieldCase", query=True),
        "instances": len(win.publisher.context),
        "lid_y": cmds.getAttr("lid_GRP.translateY"),
        "errors": [
            str(r["error"])
            for r in win.publisher.context.data.get("results", [])
            if not r["success"]
        ],
    }


def validate():
    _state["win"].api.start("validate")
    return status()


def terminal():
    _state["win"].panel.webview.emit("publisher.view", {"view": "terminal"})
    return status()


def repair():
    win = _state["win"]
    plugin = next(p for p in _state["candidates"] if p.__name__ == "CheckAssembly")
    if win.publisher.status != "failed":
        raise RuntimeError("Expected the detached lid to fail assembly validation")
    win.panel.webview.emit("publisher.view", {"view": "overview"})
    win.api.repair(plugin.id, plugin.actions[0].id)
    return status()


def publish():
    from scripts import maya_case

    win = _state["win"]
    if win.publisher.status != "validated":
        raise RuntimeError("Wait for the repaired scene to pass validation")
    # The upstream integrator specifically requires a clean context result history.
    # Recollect the repaired scene using the same public Reset and Publish controls.
    _state["fingerprint"] = maya_case.fingerprint()
    win.api.reset()
    win.api.start("publish")
    return status()


def result():

    if _state["win"].publisher.status != "published":
        raise RuntimeError("Publish has not succeeded")
    path = _state["workspace"] / "shared" / "FieldCase" / "v001" / "FieldCase.ma"
    metadata = json.loads(path.with_name(".metadata.json").read_text())
    if not path.is_file() or not metadata["representations"]:
        raise RuntimeError("The upstream integrator did not produce a representation")
    meshes = _state["fingerprint"]
    _state["win"].metadata["comment"].setText("Published   /   FieldCase.ma   /   v001")
    return dict(
        path=str(path),
        size=path.stat().st_size,
        geometry=meshes,
        metadata=metadata,
        plugins=[
            r["plugin"].__name__
            for r in _state["win"].publisher.context.data["results"]
            if r["success"]
        ],
    )


def finish():
    from maya import cmds

    _state["win"].close()
    cmds.deleteUI(_state["stage"], window=True)
    _state.clear()
    return {"closed": True}
