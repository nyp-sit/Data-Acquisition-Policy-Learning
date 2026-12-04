"""SO-ARM101 robot settings for Lab 1a (Isaac Sim 6.2, no Isaac Lab).

so101_scene.py reads this file when it builds the scene. The values are copied
from the upstream SO-ARM101 Isaac Lab config (isaac_so_arm101, robots/trs_so101/
so_arm101.py), so the simulated arm behaves like the arm used by the RL and
imitation-learning tasks. Leave this file alone during Lab 1a: Step 7 of the lab
guide tries other gains temporarily with sweep_joint.py and puts them back.

Units: rad, rad/s, N*m. Isaac Sim's USD files store angles in degrees;
so101_scene.py does the conversion.
"""

# Joint order of the SO101 articulation (base to gripper).
JOINT_NAMES = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]

# Rest pose (rad). The arm starts here and returns here when no program runs.
DEFAULT_JOINT_POS = {
    "shoulder_pan": 0.0,
    "shoulder_lift": 0.0,
    "elbow_flex": 0.0,
    "wrist_flex": 1.57,
    "wrist_roll": 0.0,
    "gripper": 0.0,
}

# PD drive of each joint motor.
#   stiffness = spring (N*m per rad of error), damping = brake (N*m per rad/s of speed)
# Shoulder Pan   moves: ALL masses               (~0.8 kg total)
# Shoulder Lift  moves: everything except base   (~0.65 kg)
# Elbow          moves: lower arm, wrist, gripper (~0.38 kg)
# Wrist Pitch    moves: wrist and gripper        (~0.24 kg)
# Wrist Roll     moves: gripper assembly         (~0.14 kg)
# Jaw            moves: only the moving jaw      (~0.034 kg)
STIFFNESS = {
    "shoulder_pan": 200.0,
    "shoulder_lift": 170.0,
    "elbow_flex": 120.0,
    "wrist_flex": 80.0,
    "wrist_roll": 50.0,
    "gripper": 60.0,
}
DAMPING = {
    "shoulder_pan": 80.0,
    "shoulder_lift": 65.0,
    "elbow_flex": 45.0,
    "wrist_flex": 30.0,
    "wrist_roll": 20.0,
    "gripper": 20.0,
}

# Motor limits: the drive's torque is capped at EFFORT_LIMIT (N*m) and the joint
# speed at VELOCITY_LIMIT (rad/s).
EFFORT_LIMIT = {
    "shoulder_pan": 1.9,
    "shoulder_lift": 1.9,
    "elbow_flex": 1.9,
    "wrist_flex": 1.9,
    "wrist_roll": 1.9,
    "gripper": 2.5,
}
VELOCITY_LIMIT = {name: 1.5 for name in JOINT_NAMES}

# Soft limits = the hard (URDF) joint range shrunk to this fraction around its
# centre. Isaac Lab uses them as a safety margin for learning tasks; this lab
# uses them for the monitor's limit bars and the "limits" column.
SOFT_JOINT_POS_LIMIT_FACTOR = 0.9

# Articulation solver settings.
# The Isaac Lab config uses 8 position iterations. The SO101's links are very light
# (12-150 g), and Isaac Sim 6.2's PhysX needs 32 iterations for the stiff joint
# drives to converge on such light links. With 8, the shoulder sags about 0.56 rad
# below its target at rest; with 32 the arm behaves like Lab 1's Isaac Sim 5.1 arm
# (about 0.13 rad with damping 65).
SELF_COLLISIONS = True
SOLVER_POSITION_ITERATIONS = 32
SOLVER_VELOCITY_ITERATIONS = 0
MAX_DEPENETRATION_VELOCITY = 5.0
