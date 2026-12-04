"""Isaac Sim start-up hook for Lab 1a: builds the SO101 scene once the app is running.

launch_live_sim.ps1 passes this file to Isaac Sim with --exec. It only schedules
so101_scene.build_scene() and returns, so Isaac Sim keeps starting up; the scene
is built a few frames later and Terminal 1 prints "SO101 scene ready".
"""

import asyncio
import os
import sys
import traceback

import omni.kit.app

# The launcher passes the tool folder in SO101_LAB_TOOL (and the number of arms in SO101_NUM_ENVS).
_tool_dir = os.environ.get("SO101_LAB_TOOL") or os.path.dirname(os.path.abspath(globals().get("__file__", ".")))
if _tool_dir not in sys.path:
    sys.path.insert(0, _tool_dir)


async def _build_when_ready():
    app = omni.kit.app.get_app()
    # Let the app finish loading its windows and extensions first.
    for _ in range(30):
        await app.next_update_async()
    try:
        import so101_scene

        await so101_scene.build_scene(int(os.environ.get("SO101_NUM_ENVS", so101_scene.NUM_ENVS)))
    except Exception:
        print(f"[so101_scene] could not build the SO101 scene:\n{traceback.format_exc()}")


asyncio.ensure_future(_build_when_ready())
