"""Open and close the SO101 gripper N times in the live sim (Lab 1a, Isaac Sim 6.2).

Reference solution for the gripper exercise in the lab guide (lab_1a\\lab1a_arm_movement_sim.docx).
It is lab_1a\\tool\\arm_forward_back.py with the exercise's edits applied.

Run from your working folder (the folder that contains lab_1a), in Terminal 2:
    & $py .\\lab_1a\\tool\\sim_exec.py .\\lab_1a\\tool\\gripper_open_close.py

The scene (so101_scene.py) calls the active program's step() once per control
step (1/30 s) from Isaac Sim's own physics loop. This program registers a step()
that sends a smooth open-close wave (closed -> open -> closed) to the gripper;
after N cycles it stops itself and the arms hold their rest pose again. Non-blocking: the existing loop drives the motion.

Joint monitoring (see the lab guide, lab_1a\\lab1a_arm_movement_sim.docx):
  - Terminal 1 gets a summary per cycle and a per-joint table at the end.
  - Any time:  & $py .\\lab_1a\\tool\\sim_exec.py -c "print_joints()"  prints all joints now.
  - Every step of env 0 is logged and saved to lab_1a\\logs\\gripper_open_close_<time>.csv.
  - The "SO101 Joint Monitor" window (lab_1a\\tool\\joint_monitor.py) opens in Isaac Sim.
"""

import math
import os
import sys
import time
from pathlib import Path

# ---------------------------------------------------------------------------
# 1. Tunable parameters
# ---------------------------------------------------------------------------
# Exercise settings: 5 open/close cycles of 3 s each, opening to 1.2 rad
# (69 deg), inside the gripper's 1.65 rad soft limit.
#
# Number of full forward+back swings. More cycles = longer run; total run time
# is CYCLES * PERIOD_S seconds of *sim* time (wall time can be longer if the
# GUI runs slower than real time).
CYCLES = 5
# Seconds per forward+back cycle. Smaller = faster swing. The PD joint drive
# has to keep up, so very short periods (well under ~0.5 s) make the joint lag
# behind the target and the real swing comes out smaller than AMPLITUDE_RAD.
# The period is rounded to a whole number of control steps (1/30 s each).
PERIOD_S = 3.0
# Peak offset from the default pose, in radians (0.6 rad ~= 34 deg each way).
# Larger values swing further but can hit the joint limits (the joint then
# stops at its end of travel) or push the arm into itself.
AMPLITUDE_RAD = 1.2
# Which joint to swing. Must be a joint name of the robot, e.g.
# "shoulder_pan" (left/right), "shoulder_lift" (forward/back), "elbow_flex",
# "wrist_flex", "wrist_roll", "gripper". Changing it moves a different joint
# with the same sine profile.
JOINT = "gripper"

# --- monitoring settings ---
# Open the live "SO101 Joint Monitor" window in Isaac Sim (lab_1a\tool\joint_monitor.py).
# False = terminal output and CSV only.
SHOW_MONITOR_WINDOW = True
# Save every step of env 0 (all joints) to a CSV in LOG_DIR when the run ends.
# Open it in Excel or pandas to plot position vs target per joint.
SAVE_CSV = True
# |torque| at or above this fraction of the effort limit counts as "saturated":
# the motor is at full strength and can't follow the target any harder.
SATURATION_FRACTION = 0.98

# Where the lab files are. sim_exec.py sends this program to the sim as text and
# sets __file__ to its full path first, so lab_1a\tool is found wherever lab_1a was
# copied to. Logs go to lab_1a\logs, next to the tool folder.
TOOL_DIR = next((p for p in Path(__file__).resolve().parents if p.name == "tool"), None)
if TOOL_DIR is None:
    raise RuntimeError("Can't find the lab_1a\\tool folder. Run this program with .\\lab_1a\\tool\\sim_exec.py "
                       f"(__file__ is {__file__!r}).")
LOG_DIR = TOOL_DIR.parent / "logs"

# ---------------------------------------------------------------------------
# 2. Find the running scene
# ---------------------------------------------------------------------------
# sim_exec.py runs this file inside the already-running Isaac Sim process. The
# launcher built the scene with so101_scene.py, which keeps it in so101_scene.lab.
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))
import so101_scene  # noqa: E402

lab = so101_scene.lab
if lab is None or not lab.ready:
    raise RuntimeError("The SO101 scene isn't loaded. Start Isaac Sim with .\\lab_1a\\tool\\launch_live_sim.ps1 "
                       "and wait for 'SO101 scene ready' in Terminal 1.")

# Stop a program that is still running (for example a previous run of this
# file), so running this script twice restarts the motion.
lab.stop_program()

# ---------------------------------------------------------------------------
# 3. Capture the robot's settings and precompute constants
# ---------------------------------------------------------------------------
joint_names = list(lab.joint_names)
# Column of the joint to drive (joints are numbered base to gripper).
joint_idx = joint_names.index(JOINT)
# Rest pose of every arm (rad), one row per arm. The swing is added to it.
default_pos = lab.default_joint_pos
# step_dt = physics dt * decimation = 1/60 * 2 = 1/30 s per control step,
# so one 2 s cycle = 60 steps and 10 cycles = 600 steps. round() rather
# than int() because 2.0 / (1/30) can come out as 59.999... in floating point.
steps_per_cycle = round(PERIOD_S / lab.step_dt)
total_steps = CYCLES * steps_per_cycle
# Step counter held in a dict so the step() function below can update it
# without a `global` declaration.
state = {"k": 0}

# ---------------------------------------------------------------------------
# 4. Joint monitoring (Python side)
# ---------------------------------------------------------------------------
# Max torque each motor may apply (N*m, from so101_robot_cfg.py). Used to
# detect saturation. Read once; it doesn't change while running.
effort_limits = lab.effort_limits.tolist()


def read_joints(env_id=0):
    """Current state of every joint of one arm, as four plain Python lists.

    pos     measured angle (rad)
    target  where the PD drive is told to go (rad) = rest pose + this program's command
    vel     measured speed (rad/s)
    torque  motor torque, capped at the effort limit (N*m)
    """
    d = lab.read(env_id)
    return d["pos"].tolist(), d["target"].tolist(), d["vel"].tolist(), d["torque"].tolist()


def print_joints(env_id=0):
    """Print a table of all joints right now.

    Call it from Terminal 2 while the sim runs (output comes back to Terminal 2):
        & $py .\\lab_1a\\tool\\sim_exec.py -c "print_joints()"
        & $py .\\lab_1a\\tool\\sim_exec.py -c "print_joints(1)"     # second arm
    """
    pos, tgt, vel, trq = read_joints(env_id)
    lims = lab.soft_limits.tolist()
    print(f"env {env_id}  step {state['k']}/{total_steps}  " + ("(swinging)" if lab.program is step else "(idle)"))
    print(f"{'joint':14s} {'pos rad':>8s} {'deg':>7s} {'target':>8s} {'error':>7s} {'vel':>7s} {'torque':>7s}  limits")
    for i, n in enumerate(joint_names):
        sat = "  SAT" if abs(trq[i]) >= SATURATION_FRACTION * effort_limits[i] else ""
        print(
            f"{n:14s} {pos[i]:+8.3f} {math.degrees(pos[i]):+7.1f} {tgt[i]:+8.3f} {tgt[i] - pos[i]:+7.3f}"
            f" {vel[i]:+7.2f} {trq[i]:+7.2f}  [{lims[i][0]:+.2f}, {lims[i][1]:+.2f}]{sat}"
        )


# Every step of env 0: [step, t, pos x6, target x6, vel x6, torque x6].
# Lives in the sim's Python namespace, so it can also be inspected live, e.g.
#   & $py .\lab_1a\tool\sim_exec.py -c "print(joint_log[-1])"
joint_log = []
csv_columns = ["step", "t"] + [f"{q}_{n}" for q in ("pos", "target", "vel", "torque") for n in joint_names]
# Running stats for the swung joint over the current cycle, printed and reset
# at the end of every cycle.
cycle_stats = {}


def reset_cycle_stats():
    cycle_stats.update(lo=math.inf, hi=-math.inf, max_err=0.0, sat=0, n=0)


def record(k):
    """Log the joint state at the end of step k and update the per-cycle stats."""
    pos, tgt, vel, trq = read_joints(0)
    joint_log.append([k, round(k * lab.step_dt, 4)] + pos + tgt + vel + trq)
    p = pos[joint_idx]
    cycle_stats["lo"] = min(cycle_stats["lo"], p)
    cycle_stats["hi"] = max(cycle_stats["hi"], p)
    cycle_stats["max_err"] = max(cycle_stats["max_err"], abs(tgt[joint_idx] - p))
    cycle_stats["sat"] += abs(trq[joint_idx]) >= SATURATION_FRACTION * effort_limits[joint_idx]
    cycle_stats["n"] += 1


def print_cycle_summary(cycle):
    # If "reached" is well short of the command, or the saturated share is
    # high, the joint can't follow this motion. Check the cause before changing
    # settings: a high drive damping makes the torque saturate whenever the joint
    # moves (shoulder_lift: damping 65 saturates above 1.9/65 = 0.03 rad/s), even
    # though the motor is strong enough. lab_1a\tool\sweep_joint.py measures which
    # AMPLITUDE_RAD / PERIOD_S combinations work, and can test other damping values.
    s = cycle_stats
    default = default_pos[0, joint_idx]
    print(
        f"[gripper_open_close] cycle {cycle}/{CYCLES}  {JOINT} reached {s['lo'] - default:+.2f} .. "
        f"{s['hi'] - default:+.2f} rad from default (commanded 0 .. +{AMPLITUDE_RAD})  "
        f"max error {s['max_err']:.2f} rad  torque saturated {100 * s['sat'] / max(s['n'], 1):.0f}% of steps"
    )


def finish_log():
    """Print a per-joint summary of the whole run and save the CSV."""
    if not joint_log:
        return
    n = len(joint_names)
    cols = list(zip(*joint_log))  # column-wise view of the log
    print(f"[gripper_open_close] joint summary over {len(joint_log)} steps (env 0):")
    print(f"  {'joint':14s} {'min pos':>8s} {'max pos':>8s} {'max |err|':>9s} {'max |tau|':>9s} {'sat %':>6s}")
    for i, name in enumerate(joint_names):
        pos, tgt, trq = cols[2 + i], cols[2 + n + i], cols[2 + 3 * n + i]
        max_err = max(abs(a - b) for a, b in zip(tgt, pos))
        sat = sum(abs(t) >= SATURATION_FRACTION * effort_limits[i] for t in trq)
        print(
            f"  {name:14s} {min(pos):+8.3f} {max(pos):+8.3f} {max_err:9.3f} "
            f"{max(abs(t) for t in trq):9.2f} {100 * sat / len(trq):6.0f}"
        )
    if SAVE_CSV:
        os.makedirs(LOG_DIR, exist_ok=True)
        path = LOG_DIR / f"gripper_open_close_{time.strftime('%Y%m%d_%H%M%S')}.csv"
        with open(path, "w", encoding="utf-8") as f:
            f.write(",".join(csv_columns) + "\n")
            for row in joint_log:
                f.write(",".join(f"{v:.5g}" for v in row) + "\n")
        print(f"[gripper_open_close] joint log saved: {path}")


reset_cycle_stats()

# ---------------------------------------------------------------------------
# 5. Open the live joint monitor window (Isaac Sim side)
# ---------------------------------------------------------------------------
# Runs lab_1a\tool\joint_monitor.py in this same Python namespace (it closes any
# monitor window that is already open and opens a fresh one), then points its
# plot at the joint being swung. Done before the arms are touched, so if the
# window fails to open the scene is left exactly as it was.
if SHOW_MONITOR_WINDOW:
    monitor_path = str(TOOL_DIR / "joint_monitor.py")
    with open(monitor_path, encoding="utf-8-sig") as f:
        exec(compile(f.read(), monitor_path, "exec"), globals())
    globals()["_joint_monitor"].set_plot_joint(JOINT)  # defined by joint_monitor.py

# ---------------------------------------------------------------------------
# 6. Start from a known pose
# ---------------------------------------------------------------------------
# Put every arm back in its rest pose, standing still, so every run starts the
# same way.
lab.reset()


# ---------------------------------------------------------------------------
# 7. The program's step(): called once per control step (1/30 s)
# ---------------------------------------------------------------------------
def step():
    k = state["k"]
    # The arm has just moved for one control step under the target set in the
    # previous call (call k-1). Log the result, and summarise each finished cycle.
    if k > 0:
        record(k - 1)
        if k % steps_per_cycle == 0:
            print_cycle_summary(k // steps_per_cycle)
            reset_cycle_stats()
    # Finished: stop this program (the arms go back to holding their rest pose)
    # and print the joint summary / save the CSV.
    if k >= total_steps:
        lab.stop_program()
        print(f"[gripper_open_close] done: {CYCLES} cycles")
        finish_log()
        return
    # Sim time since the motion started.
    t = k * lab.step_dt
    # Same target for every arm (all rows): an open-close wave.
    # The gripper's rest pose (0 rad) is closed and it can only open in the
    # positive direction (limits about -0.08 .. +1.65 rad), so a sine around 0
    # would push it into its closed stop. 0.5 * (1 - cos) instead goes smoothly
    # 0 -> +AMPLITUDE_RAD (fully open, at half the period) -> 0 (closed) once
    # per PERIOD_S. All other joints keep their rest pose.
    targets = default_pos.copy()
    targets[:, joint_idx] += AMPLITUDE_RAD * 0.5 * (1 - math.cos(2 * math.pi * t / PERIOD_S))
    lab.set_targets(targets)
    state["k"] = k + 1


# ---------------------------------------------------------------------------
# 8. Start the program and return immediately
# ---------------------------------------------------------------------------
# From the next control step on, the scene calls step(). This script returns
# right away; the motion is driven by Isaac Sim's own loop, so the GUI never freezes.
lab.start_program(step, "gripper_open_close")
print(f"Started: {CYCLES} x {PERIOD_S}s open/close cycles of {JOINT} (0 .. +{AMPLITUDE_RAD} rad), ~{CYCLES * PERIOD_S:.0f}s total")
