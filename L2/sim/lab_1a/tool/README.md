# SO-101 simulation tools (Lab 1a, Isaac Sim 6.2)

These tools move the SO-ARM101 inside a running Isaac Sim 6.2 (`C:\isaacsim`) and monitor its joints.
They don't need Isaac Lab. They are the Isaac Sim 6.2 version of Lab 1's tools and the simulation counterparts
of the real-arm Lab 1 tools. The lab guide is `..\lab1a_arm_movement_sim.docx`.

Run everything from your **working folder** (the folder that contains `lab_1a`), so every path starts with `.\lab_1a\`.

| File | Purpose |
| --- | --- |
| `launch_live_sim.ps1` | Terminal 1: starts Isaac Sim 6.2 with the code socket on 127.0.0.1:8226 and builds the SO101 scene (default 2 arms) |
| `so101_startup.py` | Start-up hook the launcher passes to Isaac Sim; it calls `so101_scene.build_scene()` |
| `so101_scene.py` | Builds the scene (desk, lights, PhysX, the arms) and runs the 30 Hz control loop. Programs use `so101_scene.lab` |
| `so101_robot_cfg.py` | SO101 drive settings (stiffness, damping, torque and speed limits, rest pose), copied from the Isaac Lab SO-ARM101 config |
| `sim_exec.py` | Terminal 2: sends a program or one line of Python into the running sim and prints the reply |
| `arm_forward_back.py` | Swings one joint (default `shoulder_lift`, ±0.6 rad, 10 × 2 s) with a monitor window, per-swing summary and CSV log |
| `joint_monitor.py` | The "SO101 Joint Monitor" window: position, target, error, velocity, torque and limits per joint. Also defines `print_gains()` |
| `sweep_joint.py` | Tries every amplitude × period for one joint and prints SAT % / max error tables. Can override stiffness/damping for the sweep only |
| `plot_joint_log.py` | Plots a CSV log from `..\logs\` (runs outside the sim) |
| `solutions\gripper_open_close.py` | Lab 1a exercise solution |

The robot model is in `..\assets\so101\`: the URDF and meshes from TheRobotStudio (`urdf\`), and the USD that
Isaac Sim 6.2's URDF importer made from it (`usd\so_arm101\so_arm101.usda`).

Logs (`arm_forward_back_<time>.csv`, `gripper_open_close_<time>.csv`, `sweep_<joint>_<time>.csv`) are written to `lab_1a\logs\`,
wherever `lab_1a` was copied to. `sim_exec.py` sets `__file__` in the sim before it sends a program, so the programs can find
their own folder. Always run the programs through `.\lab_1a\tool\sim_exec.py`.

## Quick start

```powershell
# Terminal 1
cd C:\EmbodiedAI                                   # your working folder
.\lab_1a\tool\launch_live_sim.ps1 -NumEnvs 2       # wait for "SO101 scene ready"

# Terminal 2
cd C:\EmbodiedAI
$py = "C:\isaacsim\kit\python\python.exe"         # Isaac Sim's own Python
& $py .\lab_1a\tool\sim_exec.py --ping
& $py .\lab_1a\tool\sim_exec.py .\lab_1a\tool\joint_monitor.py      # monitor window
& $py .\lab_1a\tool\sim_exec.py -c "print_gains()"                 # stiffness, damping, limits
& $py .\lab_1a\tool\sim_exec.py .\lab_1a\tool\arm_forward_back.py  # swing test (results print in Terminal 1)
& $py .\lab_1a\tool\sim_exec.py -c "print_joints()"                # snapshot of every joint
& $py .\lab_1a\tool\plot_joint_log.py                              # plot the newest log
```

Stop a motion early (the log is still saved): `& $py .\lab_1a\tool\sim_exec.py -c "total_steps = 0"`.
Close the monitor window: `& $py .\lab_1a\tool\sim_exec.py -c "close_joint_monitor()"`.
Rebuild the scene with another number of arms, without restarting:
`& $py .\lab_1a\tool\sim_exec.py -c "import so101_scene; await so101_scene.build_scene(4)"`.

Isaac Sim 6.2 (this build) can hang while it closes, with or without the SO101 scene. If `kit.exe` is still in
Task Manager a minute after you closed the window, end it there; the logs are already saved.

If Isaac Sim is installed somewhere else, start it with `-IsaacSim <folder>` and set `$py` to that folder's
`kit\python\python.exe`.

Use `kit\python\python.exe`, not `python.bat`: `python.bat` can't pass arguments that contain brackets, such as
`-c "print_gains()"` (cmd reports `) was unexpected at this time`).

## Rules for code you send into the sim

- It runs inside Isaac Sim's own loop. Never use a `while` loop or `time.sleep()` that waits for the motion: the GUI freezes.
  The lab programs register a step function with `lab.start_program()` and return at once; the sim's loop then drives the motion.
- Inside `-c "..."`, use single quotes for Python strings (`state['k']`). PowerShell strips double quotes.
- Names you define stay in the sim until it restarts (`print_joints`, `joint_log`, `state`, `lab`, ...).

## Why 32 solver iterations

The Isaac Lab SO-ARM101 config uses 8 PhysX position iterations. The SO101's links are very light (12–150 g), and with 8
iterations Isaac Sim 6.2's PhysX doesn't converge the stiff joint drives: the shoulder sags about 0.56 rad below its
target at rest. With 32 (`SOLVER_POSITION_ITERATIONS` in `so101_robot_cfg.py`) the arm behaves like Lab 1's Isaac Sim
5.1 arm, so the lab's reference numbers carry over.
