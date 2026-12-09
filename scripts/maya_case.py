"""Build and publish a real Maya equipment case using official Pyblish plugins.

Run only inside a new demo workspace. Maya and Pyblish are optional host dependencies.
"""

import hashlib
import json
from pathlib import Path

ASSET = "FieldCase"
BODY = "model_GRP"
LID = "lid_GRP"


def build(workspace):
    from maya import cmds

    workspace = Path(workspace).resolve()
    workspace.mkdir(parents=True, exist_ok=False)
    if cmds.file(query=True, sceneName=True) or cmds.file(query=True, modified=True):
        raise RuntimeError("The model demo requires a fresh untitled scene")
    cmds.workspace(str(workspace), newWorkspace=True)
    cmds.workspace(str(workspace), openWorkspace=True)
    cmds.workspace(saveWorkspace=True)
    body = cmds.group(empty=True, name=BODY)
    lid = cmds.group(empty=True, name=LID)
    finish = {}
    for name, rgb in {
        "Graphite": (0.065, 0.082, 0.101),
        "Amber": (0.85, 0.32, 0.042),
        "Alloy": (0.49, 0.57, 0.65),
        "Seal": (0.021, 0.027, 0.034),
    }.items():
        shader = cmds.shadingNode("blinn", asShader=True, name=name)
        cmds.setAttr(shader + ".color", *rgb, type="double3")
        sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=name + "SG")
        cmds.connectAttr(shader + ".outColor", sg + ".surfaceShader")
        finish[name] = sg

    def box(name, size, pos, material, group, radius=0.075):
        node = cmds.polyCube(name=name, width=size[0], height=size[1], depth=size[2], ch=False)[0]
        cmds.polyBevel3(
            node + ".e[*]",
            fraction=radius,
            segments=3,
            offsetAsFraction=False,
            constructionHistory=False,
        )
        cmds.move(*pos, node, absolute=True)
        cmds.parent(node, group)
        cmds.sets(node, edit=True, forceElement=finish[material])

    box("Shell", (7.2, 2.35, 4.3), (0, 1.44, 0), "Amber", body, 0.18)
    box("BottomRail", (7.25, 0.25, 4.35), (0, 0.37, 0), "Graphite", body)
    box("Gasket", (7.24, 0.15, 4.32), (0, 2.61, 0), "Seal", body, 0.035)
    box("Lid", (7.28, 0.54, 4.38), (0, 2.93, 0), "Graphite", lid, 0.16)
    box("LidInset", (6.4, 0.08, 3.54), (0, 3.205, 0), "Amber", lid, 0.03)
    for i, x in enumerate((-2.62, -1.76, 1.76, 2.62)):
        box("LidRib%d" % i, (0.19, 0.12, 3.3), (x, 3.27, 0), "Graphite", lid, 0.04)
    for i, x in enumerate((-2.38, 2.38)):
        box("LatchBase%d" % i, (0.72, 1.06, 0.2), (x, 2.22, 2.19), "Graphite", body)
        box("Latch%d" % i, (0.44, 0.73, 0.15), (x, 2.26, 2.33), "Alloy", body)
        box("LatchPin%d" % i, (0.49, 0.13, 0.18), (x, 2.45, 2.42), "Seal", body, 0.04)
    for i, x in enumerate((-3.35, 3.35)):
        for j, z in enumerate((-1.94, 1.94)):
            box("Foot%d%d" % (i, j), (0.62, 0.36, 0.56), (x, 0.23, z), "Seal", body)
            box("Corner%d%d" % (i, j), (0.57, 1.98, 0.56), (x, 1.5, z), "Graphite", body)
    for i, x in enumerate((-0.91, 0.91)):
        box("HandleBracket%d" % i, (0.32, 0.4, 0.62), (x, 1.77, 2.38), "Alloy", body)
    box("HandleGrip", (2.13, 0.29, 0.38), (0, 1.74, 2.7), "Graphite", body)
    box("Plate", (1.35, 0.075, 0.6), (0, 3.29, 0), "Alloy", lid, 0.03)
    cmds.setAttr(lid + ".translateY", 1.65)
    objset = cmds.sets(body, lid, name=ASSET)
    for key, value in (("id", "pyblish.starter.instance"), ("family", "starter.model")):
        cmds.addAttr(objset, longName=key, dataType="string")
        cmds.setAttr(objset + "." + key, value, type="string")
    cmds.select(clear=True)
    scene = workspace / "FieldCase_work.ma"
    cmds.file(rename=str(scene))
    cmds.file(save=True, type="mayaAscii")
    return scene


def fingerprint():
    import maya.api.OpenMaya as om
    from maya import cmds

    meshes = {}
    for path in sorted(cmds.ls(type="mesh", long=True, noIntermediate=True)):
        selection = om.MSelectionList()
        selection.add(path)
        mesh = om.MFnMesh(selection.getDagPath(0))
        points = [[round(v, 4) for v in (p.x, p.y, p.z)] for p in mesh.getPoints(om.MSpace.kWorld)]
        # Normalize negative zero across Maya ASCII round trips.
        points = [[v or 0.0 for v in xyz] for xyz in points]
        counts, indices = mesh.getVertices()
        shaders, faces = mesh.getConnectedShaders(0)
        names = [om.MFnDependencyNode(s).name() for s in shaders]
        data = [points, list(counts), list(indices), [names[i] for i in faces]]
        meshes[path] = {
            "vertices": mesh.numVertices,
            "faces": mesh.numPolygons,
            "materials": names,
            "sha256": hashlib.sha256(json.dumps(data).encode()).hexdigest(),
        }
    return meshes


def plugins():
    import pyblish.api as api
    import pyblish_maya
    from maya import cmds
    from pyblish_maya.plugins.collect_current_file import CollectMayaCurrentFile
    from pyblish_maya.plugins.collect_workspace import CollectMayaWorkspace
    from pyblish_starter import api as starter
    from pyblish_starter.plugins.collect_instances import CollectStarterInstances
    from pyblish_starter.plugins.extract_model import ExtractStarterModel
    from pyblish_starter.plugins.integrate_asset import IntegrateStarterAsset
    from pyblish_starter.plugins.validate_model_hierarchy import ValidateStarterModelHierarchy
    from pyblish_starter.plugins.validate_single_assembly import ValidateStarterSingleAssembly

    starter.register_root(cmds.workspace(query=True, rootDirectory=True))
    if not pyblish_maya.is_setup():
        pyblish_maya.setup(menu=False)

    class SeatLid(api.Action):
        label = "Seat lid under model_GRP"
        on = "failed"

        def process(self, context, plugin):
            instance = next(i for i in context if i.name == ASSET)
            if set(instance) != {BODY, LID}:
                raise RuntimeError("Expected the demo shell and detached lid")
            cmds.parent(LID, BODY)
            cmds.setAttr(LID + ".translateY", 0)
            cmds.sets(LID, remove=ASSET)
            instance[:] = cmds.sets(ASSET, query=True)
            self.log.info("Seated lid and updated the publish set")

    class CheckAssembly(ValidateStarterSingleAssembly):
        actions = [SeatLid]

    from pyblish.plugins.collect_current_date import CollectCurrentDate
    from pyblish.plugins.collect_current_user import CollectCurrentUser

    return [
        CollectCurrentDate,
        CollectCurrentUser,
        CollectMayaCurrentFile,
        CollectMayaWorkspace,
        CollectStarterInstances,
        CheckAssembly,
        ValidateStarterModelHierarchy,
        ExtractStarterModel,
        IntegrateStarterAsset,
    ]
