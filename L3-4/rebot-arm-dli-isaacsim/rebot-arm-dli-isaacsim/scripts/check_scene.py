#!/usr/bin/env python3
"""Check a scene against what so101_teleop.py expects, without changing any file.

Run with Isaac Sim's Python from the project folder:
    C:\\isaacsim\\python.bat scripts\\check_scene.py scenes\\my_vials_scene.usda
For a custom task, pass the same configs you will launch with:
    C:\\isaacsim\\python.bat scripts\\check_scene.py scenes\\so101_green_cube.usda ^
        --grasp-config config\\grasp_config_so101_cube.json ^
        --dr-config config\\domain_randomization_so101_cube.json

so101_teleop.py rebuilds (overwrites) the --scene file with the default scene
when any of these checks fail, so run this before using a custom scene.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import build_scene_so101 as scene_builder  # starts a headless Isaac Sim if pxr is not yet available  # noqa: E402
from pxr import Usd  # noqa: E402


def _has_collider(stage, path: str) -> bool:
    from pxr import UsdPhysics

    prim = stage.GetPrimAtPath(path)
    return bool(prim) and prim.HasAPI(UsdPhysics.CollisionAPI)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("scene")
    parser.add_argument("--grasp-config", default="config/grasp_config_so101.json")
    parser.add_argument("--dr-config", default="config/domain_randomization_so101.json")
    args, _unknown = parser.parse_known_args()

    def _resolve(path: str) -> Path:
        candidate = Path(path)
        if candidate.is_absolute() or candidate.exists():
            return candidate.resolve()
        return (PROJECT_ROOT / candidate).resolve()

    scene = _resolve(args.scene)
    stage = Usd.Stage.Open(str(scene))
    if stage is None:
        print(f"Cannot open {scene}")
        return 1
    dr_path, grasp_path = _resolve(args.dr_config), _resolve(args.grasp_config)
    dr = json.loads(dr_path.read_text(encoding="utf-8"))
    grasp = json.loads(grasp_path.read_text(encoding="utf-8"))
    required = {
        "side camera": dr["side_camera"]["prim_path"],
        "wrist camera": dr["front_camera"]["prim_path"],
        "wrist camera mount": dr["front_camera"]["mount_prim_path"],
        "overhead camera": dr["external_camera"]["prim_path"],
        "overhead camera mount": dr["external_camera"]["mount_prim_path"],
        "success region prim": grasp["vial_rack_prim_path"],
        "workspace": grasp["workspace_prim_path"],
        "robot articulation root": grasp["robot_prim_path"],
        "dome light": "/World/Lights/Dome",
        "key light": "/World/Lights/Key",
        **{f"task object {name}": path for name, path in grasp["target_prim_paths"].items()},
    }
    missing = 0
    print(f"Scene: {scene}")
    print(f"Grasp config: {grasp_path}")
    print(f"DR config: {dr_path}")
    for label, path in required.items():
        ok = stage.GetPrimAtPath(path).IsValid()
        missing += not ok
        print(f"  {'OK     ' if ok else 'MISSING'} {label:24s} {path}")
    from pxr import UsdPhysics

    for name, path in grasp["target_prim_paths"].items():
        prim = stage.GetPrimAtPath(path)
        if not prim.IsValid():
            continue
        checks = {
            "active (not switched off)": prim.IsActive(),
            "rigid body": prim.HasAPI(UsdPhysics.RigidBodyAPI),
            "mass API": prim.HasAPI(UsdPhysics.MassAPI),
            "child 'collider' with collision": _has_collider(stage, f"{path}/collider"),
            "listed in dr-config objects": name in dr.get("objects", {}),
        }
        for label, ok in checks.items():
            missing += not ok
            print(f"  {'OK     ' if ok else 'MISSING'} {name}: {label}")
    for name in dr.get("objects", {}):
        if name not in grasp["target_prim_paths"]:
            print(f"  WARNING dr-config object '{name}' is not in grasp-config target_prim_paths (ignored)")
    configured = scene_builder.so101_scene_is_configured(stage)
    print(f"  {'OK     ' if configured else 'FAILED '} robot, wrist camera, camera apertures, vial physics (so101_scene_is_configured)")
    if missing == 0 and configured:
        print("SCENE OK: so101_teleop.py will use it as it is")
        result = 0
    else:
        print(
            "SCENE NOT READY: fix the items above before launching. A missing prim or a "
            "failed robot/camera check makes so101_teleop.py overwrite this scene file with "
            "the default vial scene; a mismatch with the configs makes it fail or record the wrong task."
        )
        result = 1
    app = getattr(scene_builder, "_simulation_app", None)
    if app is not None:
        app.close()
    return result


if __name__ == "__main__":
    raise SystemExit(main())
