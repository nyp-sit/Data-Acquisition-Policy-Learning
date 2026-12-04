"""Find swing settings a joint can actually follow: sweep amplitude x period in the live sim.

Run from your working folder (the folder that contains lab_1a), in Terminal 2:
    & $py .\\lab_1a\\tool\\sim_exec.py .\\lab_1a\\tool\\sweep_joint.py

For every combination of CENTERS_RAD x AMPLITUDES_RAD x PERIODS_S it moves JOINT
(all arms) along   target = default + center + amplitude * sin(2*pi*t / period)
for CYCLES_PER_TRIAL cycles, and measures the LAST cycle (the first one is
allowed to settle):

  sat %    share of steps with |torque| >= 98% of the motor's maximum
  max err  largest |target - position| (rad)
  reached  lowest .. highest position, relative to default + center (rad)
  max vel  largest |velocity| (rad/s); the sim caps joints at 1.5 rad/s

An amplitude of 0 just holds the joint at the center, which shows whether the
motor can even carry the arm in that pose.

At the end, Terminal 1 shows one table per center (rows = amplitude,
columns = period) and the results are saved to lab_1a\\logs\\sweep_<joint>_<time>.csv.
They also stay in the sim as `sweep_results` (list of dicts).

Like arm_forward_back.py it registers a step() with the scene (so101_scene.py)
and returns immediately, so the GUI keeps running. Total sim time is printed
when it starts.
"""

import math
import os
import sys
import time
from pathlib import Path

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
JOINT = "shoulder_lift"
# Offsets from the default pose to swing around (rad). Moving the center
# changes how much of the arm's weight the joint has to hold.
CENTERS_RAD = [0.0]
AMPLITUDES_RAD = [0.0, 0.1, 0.2, 0.3, 0.4, 0.6]
PERIODS_S = [2.0, 3.0, 4.0, 6.0]
CYCLES_PER_TRIAL = 2
# Time to move smoothly to a new center (or rest) before each trial.
SETTLE_S = 1.0
# What-if test of the joint's drive gains, applied only for this sweep and
# restored afterwards (None = keep the robot config's value). Nothing is saved
# to the robot config; edit lab_1a\tool\so101_robot_cfg.py for that.
# Lab 1a, Step 7: first run with both None (the robot config), then try DAMPING_OVERRIDE = 10.
STIFFNESS_OVERRIDE = None
DAMPING_OVERRIDE = None
# What counts as "good" in the printed tables.
GOOD_SAT_PCT = 5.0
GOOD_ERR_RAD = 0.10
SATURATION_FRACTION = 0.98
# Logs go to lab_1a\logs. sim_exec.py sets __file__ before it sends this file (see arm_forward_back.py).
TOOL_DIR = next((p for p in Path(__file__).resolve().parents if p.name == "tool"), None)
if TOOL_DIR is None:
    raise RuntimeError("Can't find the lab_1a\\tool folder. Run this program with .\\lab_1a\\tool\\sim_exec.py "
                       f"(__file__ is {__file__!r}).")
LOG_DIR = TOOL_DIR.parent / "logs"

# ---------------------------------------------------------------------------
# Setup (same approach as arm_forward_back.py)
# ---------------------------------------------------------------------------
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))
import so101_scene  # noqa: E402

lab = so101_scene.lab
if lab is None or not lab.ready:
    raise RuntimeError("The SO101 scene isn't loaded. Start Isaac Sim with .\\lab_1a\\tool\\launch_live_sim.ps1 "
                       "and wait for 'SO101 scene ready' in Terminal 1.")
lab.stop_program()  # stop any motion program that is still running
joint_idx = lab.joint_index(JOINT)
effort_limit = lab.effort_limits[joint_idx]
default = lab.default_joint_pos[0, joint_idx]
dt = lab.step_dt
orig_gains = (float(lab.stiffness[0, joint_idx]), float(lab.damping[0, joint_idx]))


def set_gains(stiffness, damping):
    """Write the joint's drive gains to the physics engine (all arms). Not saved anywhere."""
    lab.set_gains(JOINT, stiffness=stiffness, damping=damping)


gains = (STIFFNESS_OVERRIDE if STIFFNESS_OVERRIDE is not None else orig_gains[0],
         DAMPING_OVERRIDE if DAMPING_OVERRIDE is not None else orig_gains[1])
settle_steps = round(SETTLE_S / dt)

# One trial per (center, amplitude, period). A hold (amplitude 0) needs only one period.
trials = []
for c in CENTERS_RAD:
    for a in AMPLITUDES_RAD:
        for p in PERIODS_S[:1] if a == 0 else PERIODS_S:
            steps_per_cycle = round(p / dt)
            trials.append(dict(center=c, amp=a, period=p, spc=steps_per_cycle,
                               motion_steps=CYCLES_PER_TRIAL * steps_per_cycle))
total_s = sum(SETTLE_S + t["motion_steps"] * dt for t in trials)
sweep_results = []
sweep = {"i": 0, "j": 0, "prev_center": 0.0, "stats": None}


def new_stats():
    return dict(lo=math.inf, hi=-math.inf, max_err=0.0, max_vel=0.0, sat=0, n=0)


def target_offset(tr, j):
    """Joint target relative to the default pose at step j of trial tr."""
    if j < settle_steps:  # smooth (cosine) move from the previous center
        f = 0.5 * (1 - math.cos(math.pi * j / settle_steps))
        return sweep["prev_center"] + (tr["center"] - sweep["prev_center"]) * f
    t = (j - settle_steps) * dt
    return tr["center"] + tr["amp"] * math.sin(2 * math.pi * t / tr["period"])


def finish():
    lab.stop_program()
    set_gains(*orig_gains)
    print(f"[sweep] done: {len(trials)} trials of {JOINT}, stiffness {gains[0]:g}, damping {gains[1]:g}"
          f" (restored to {orig_gains[0]:g} / {orig_gains[1]:g})")
    for c in CENTERS_RAD:
        rows = [r for r in sweep_results if r["center"] == c]
        hold = next((r for r in rows if r["amp"] == 0), None)
        print(f"\n[sweep] {JOINT}, center {c:+.2f} rad from default"
              + (f"  (hold only: sat {hold['sat_pct']:.0f}%, err {hold['max_err']:.3f}, sits at {hold['hi']:+.3f})" if hold else ""))
        print(f"  cell = sat% / max err (rad);  * = good (sat <= {GOOD_SAT_PCT:g}%, err <= {GOOD_ERR_RAD:g} rad)")
        print("  amp \\ period " + "".join(f"{p:>14.1f}s" for p in PERIODS_S))
        for a in [a for a in AMPLITUDES_RAD if a > 0]:
            cells = []
            for p in PERIODS_S:
                r = next(r for r in rows if r["amp"] == a and r["period"] == p)
                good = r["sat_pct"] <= GOOD_SAT_PCT and r["max_err"] <= GOOD_ERR_RAD
                cells.append(f"{r['sat_pct']:5.0f}% / {r['max_err']:.2f}{'*' if good else ' '}")
            print(f"  {a:>10.2f}   " + "".join(f"{c_:>15s}" for c_ in cells))
    os.makedirs(LOG_DIR, exist_ok=True)
    path = LOG_DIR / f"sweep_{JOINT}_{time.strftime('%Y%m%d_%H%M%S')}.csv"
    keys = ["center", "amp", "period", "sat_pct", "max_err", "lo", "hi", "max_vel", "peak_vel_needed"]
    with open(path, "w", encoding="utf-8") as f:
        f.write("stiffness,damping," + ",".join(keys) + "\n")
        for r in sweep_results:
            f.write(f"{gains[0]:g},{gains[1]:g}," + ",".join(f"{r[k]:.4g}" for k in keys) + "\n")
    print(f"\n[sweep] results saved: {path}")


def finish_trial(i, tr):
    s = sweep["stats"]
    sweep_results.append(dict(center=tr["center"], amp=tr["amp"], period=tr["period"],
                              sat_pct=100 * s["sat"] / max(s["n"], 1), max_err=s["max_err"],
                              lo=s["lo"], hi=s["hi"], max_vel=s["max_vel"],
                              peak_vel_needed=2 * math.pi * tr["amp"] / tr["period"]))
    r = sweep_results[-1]
    print(f"[sweep] {i + 1}/{len(trials)} center {r['center']:+.2f} amp {r['amp']:.2f} period {r['period']:.1f}s: "
          f"sat {r['sat_pct']:.0f}%  max err {r['max_err']:.3f}  reached {r['lo']:+.2f}..{r['hi']:+.2f}  "
          f"max vel {r['max_vel']:.2f}")
    sweep.update(i=i + 1, j=0, prev_center=tr["center"], stats=new_stats())


def step():
    # Any error in this tool must not leave the gains changed, so put them back
    # and report instead.
    try:
        _step()
    except Exception as ex:
        lab.stop_program()
        set_gains(*orig_gains)
        print(f"[sweep] stopped by an error: {ex!r}")


def _step():
    i, j = sweep["i"], sweep["j"]
    # The joint has just moved for one control step under the target set at
    # step j-1. Measure that result, but only during the last cycle of the motion.
    if j > 0:
        tr = trials[i]
        if j - 1 >= settle_steps + (CYCLES_PER_TRIAL - 1) * tr["spc"]:
            s = sweep["stats"]
            d = lab.read(0)
            pos, tgt, vel, trq = (float(d[k][joint_idx]) for k in ("pos", "target", "vel", "torque"))
            rel = pos - default - tr["center"]
            s["lo"], s["hi"] = min(s["lo"], rel), max(s["hi"], rel)
            s["max_err"] = max(s["max_err"], abs(tgt - pos))
            s["max_vel"] = max(s["max_vel"], abs(vel))
            s["sat"] += abs(trq) >= SATURATION_FRACTION * effort_limit
            s["n"] += 1
        if j >= settle_steps + tr["motion_steps"]:  # trial finished
            finish_trial(i, tr)
            i, j = sweep["i"], sweep["j"]
    if i >= len(trials):
        finish()
        return
    # Next target for every arm: rest pose + this trial's motion on JOINT.
    targets = lab.default_joint_pos.copy()
    targets[:, joint_idx] += target_offset(trials[i], j)
    lab.set_targets(targets)
    sweep["j"] = j + 1


sweep["stats"] = new_stats()
lab.reset()
set_gains(*gains)
lab.start_program(step, "sweep_joint")
print(f"[sweep] started: {len(trials)} trials of {JOINT} (stiffness {gains[0]:g}, damping {gains[1]:g}), "
      f"about {total_s:.0f} s of sim time. Results print in Terminal 1.")
