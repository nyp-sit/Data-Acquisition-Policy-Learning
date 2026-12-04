"""Build the SO101 lab scene inside a running Isaac Sim 6.2 and drive it (Lab 1a).

You don't run this file yourself. .\\lab_1a\\tool\\launch_live_sim.ps1 starts Isaac Sim
with it, and it builds the scene as soon as the app is ready:

  - a ground plane, lights and a physics scene (PhysX, 60 physics steps per second)
  - NUM_ENVS copies of the SO-ARM101 (lab_1a\\assets\\so101\\usd), one per "env",
    with the drive settings from so101_robot_cfg.py
  - a control loop that runs every DECIMATION physics steps (30 times per second)

The lab programs (arm_forward_back.py, joint_monitor.py, sweep_joint.py, ...) get the
running scene with
    import so101_scene
    lab = so101_scene.lab
and use its methods: lab.read(), lab.set_targets(), lab.start_program(), ...

How a program moves the arm without freezing the GUI: Isaac Sim's own loop steps
the physics. After every control step (1/30 s) this file calls the active
program's step function once. The program reads the joints, sets new joint
targets and returns at once. With no program running, every joint is held at
its rest pose (DEFAULT_JOINT_POS), like Isaac Lab's zero agent in Lab 1.

To rebuild the scene by hand (for example with 4 arms), in Terminal 2:
    & $py .\\lab_1a\\tool\\sim_exec.py -c "import so101_scene; await so101_scene.build_scene(4)"
"""

import math
import sys
import traceback
from pathlib import Path

import numpy as np
import omni.kit.app
import omni.timeline
import omni.usd
from pxr import Gf, PhysxSchema, Sdf, UsdGeom, UsdLux, UsdPhysics

# ---------------------------------------------------------------------------
# Scene settings
# ---------------------------------------------------------------------------
NUM_ENVS = 2  # arms in the scene (the launcher's -NumEnvs overrides this)
ENV_SPACING = 0.6  # m between neighbouring arms (along y)
PHYSICS_DT = 1.0 / 60.0  # s per physics step, as in the Isaac Lab Reach task
DECIMATION = 2  # physics steps per control step -> control step = 1/30 s
GROUND_Z = 0.0  # m. The floor is the desk the arm is clamped to (Isaac Lab's Reach task puts a table top at the base's height)
PHYSICS_DEVICE = "cuda:0"  # PhysX on the GPU, as in Isaac Lab (it also reports joint speeds the same way)

TOOL_DIR = Path(__file__).resolve().parent
LAB_DIR = TOOL_DIR.parent
ROBOT_USD = LAB_DIR / "assets" / "so101" / "usd" / "so_arm101" / "so_arm101.usda"

if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))
import so101_robot_cfg as cfg  # noqa: E402  (the robot settings, next to this file)

# The running scene. None until build_scene() has finished.
lab = None


class SO101Lab:
    """The SO101 arms in the running sim: read joints, set targets, run programs.

    All arrays are numpy, one row per arm (env) and one column per joint, in the
    order of joint_names. Angles in rad, speeds in rad/s, torques in N*m.
    """

    def __init__(self, robots, num_envs: int):
        self.robots = robots  # isaacsim.core.experimental.prims.Articulation over all arms
        self.num_envs = num_envs
        self.joint_names = list(robots.dof_names)
        self.num_joints = len(self.joint_names)
        self.physics_dt = PHYSICS_DT
        self.decimation = DECIMATION
        self.step_dt = PHYSICS_DT * DECIMATION  # one control step = 1/30 s
        per_joint = lambda d: np.array([d[n] for n in self.joint_names], dtype=np.float64)  # noqa: E731
        self.default_joint_pos = np.tile(per_joint(cfg.DEFAULT_JOINT_POS), (num_envs, 1))
        self.effort_limits = per_joint(cfg.EFFORT_LIMIT)
        self.velocity_limits = per_joint(cfg.VELOCITY_LIMIT)
        self.stiffness = np.tile(per_joint(cfg.STIFFNESS), (num_envs, 1))
        self.damping = np.tile(per_joint(cfg.DAMPING), (num_envs, 1))
        # Hard limits = the joint's real end of travel (from the URDF).
        lower, upper = robots.get_dof_limits()
        self.hard_limits = np.stack([lower.numpy()[0], upper.numpy()[0]], axis=1).astype(np.float64)
        # Soft limits = the hard range shrunk around its centre (Isaac Lab's soft_joint_pos_limit_factor).
        mid = self.hard_limits.mean(axis=1)
        half = 0.5 * (self.hard_limits[:, 1] - self.hard_limits[:, 0]) * cfg.SOFT_JOINT_POS_LIMIT_FACTOR
        self.soft_limits = np.stack([mid - half, mid + half], axis=1)
        self._targets = self.default_joint_pos.copy()
        self.program = None  # step function of the program that drives the arms, or None
        self.program_name = None
        self.step_count = 0  # control steps since the scene was built
        self._substep = 0
        self._callback_id = None
        self.ready = False

    # -- joint data ---------------------------------------------------------
    def read(self, env_id=None):
        """Current joint state: dict of pos, target, vel, torque (and error = target - pos).

        torque is the PD drive's torque, computed the same way as PhysX's implicit
        drive and Isaac Lab's applied_torque:
            torque = stiffness * (target - pos) + damping * (0 - vel), capped at +/- effort limit
        With env_id=None every row (arm) is returned; with env_id=k only arm k (1-D arrays).
        """
        pos = self.robots.get_dof_positions().numpy().astype(np.float64)
        vel = self.robots.get_dof_velocities().numpy().astype(np.float64)
        tgt = self._targets.copy()
        torque = np.clip(self.stiffness * (tgt - pos) - self.damping * vel, -self.effort_limits, self.effort_limits)
        data = {"pos": pos, "target": tgt, "vel": vel, "torque": torque, "error": tgt - pos}
        if env_id is not None:
            data = {k: v[env_id] for k, v in data.items()}
        return data

    def set_targets(self, targets):
        """Tell every joint motor where to go (rad). Shape (num_envs, num_joints) or (num_joints,)."""
        targets = np.broadcast_to(np.asarray(targets, dtype=np.float64), (self.num_envs, self.num_joints)).copy()
        self._targets = targets
        self.robots.set_dof_position_targets(targets.astype(np.float32))

    def joint_index(self, name: str) -> int:
        return self.joint_names.index(name)

    # -- drive settings -----------------------------------------------------
    def set_gains(self, joint: str, stiffness=None, damping=None):
        """Change one joint's PD gains on every arm, in the running sim only (not saved anywhere)."""
        j = self.joint_index(joint)
        if stiffness is not None:
            self.stiffness[:, j] = stiffness
        if damping is not None:
            self.damping[:, j] = damping
        self.robots.set_dof_gains(self.stiffness.astype(np.float32), self.damping.astype(np.float32))

    def reset(self):
        """Put every arm back in its rest pose, standing still, with targets at the rest pose."""
        self.robots.set_dof_positions(self.default_joint_pos.astype(np.float32))
        self.robots.set_dof_velocities(np.zeros_like(self.default_joint_pos, dtype=np.float32))
        self.set_targets(self.default_joint_pos)

    # -- programs -----------------------------------------------------------
    def start_program(self, step_fn, name: str):
        """Call step_fn() once per control step (1/30 s) until stop_program(). Replaces any running program."""
        self.program, self.program_name = step_fn, name

    def stop_program(self):
        """Stop the running program and hold every joint at its rest pose again."""
        self.program, self.program_name = None, None
        self.set_targets(self.default_joint_pos)

    def controller_name(self) -> str:
        return f"{self.program_name} running" if self.program else "holding rest pose"

    def _on_physics_step(self, dt, context):
        self._substep += 1
        if self._substep < self.decimation:
            return
        self._substep = 0
        self.step_count += 1
        if self.program is None:
            return
        try:
            self.program()
        except Exception:
            # An error in a lab program must not break the sim: stop it and report.
            name = self.program_name
            self.stop_program()
            print(f"[so101_scene] {name} stopped by an error:\n{traceback.format_exc()}")

    def close(self):
        from isaacsim.core.simulation_manager import SimulationManager

        if self._callback_id is not None:
            SimulationManager.deregister_callback(self._callback_id)
            self._callback_id = None
        self.program = None
        self.ready = False


def _set_drive(joint_prim, name: str):
    """Write the robot config's drive settings into one USD joint (USD stores angles in degrees)."""
    drive = UsdPhysics.DriveAPI.Apply(joint_prim, "angular")
    deg = math.pi / 180.0  # N*m/rad -> N*m/deg
    drive.CreateTypeAttr("force")
    drive.CreateStiffnessAttr(cfg.STIFFNESS[name] * deg)
    drive.CreateDampingAttr(cfg.DAMPING[name] * deg)
    drive.CreateMaxForceAttr(cfg.EFFORT_LIMIT[name])
    drive.CreateTargetPositionAttr(math.degrees(cfg.DEFAULT_JOINT_POS[name]))
    PhysxSchema.PhysxJointAPI.Apply(joint_prim).CreateMaxJointVelocityAttr(math.degrees(cfg.VELOCITY_LIMIT[name]))
    state = UsdPhysics.JointStateAPI.Apply(joint_prim, "angular") if hasattr(UsdPhysics, "JointStateAPI") else None
    if state is None:
        state = PhysxSchema.JointStateAPI.Apply(joint_prim, "angular")
    state.CreatePositionAttr(math.degrees(cfg.DEFAULT_JOINT_POS[name]))
    state.CreateVelocityAttr(0.0)


def _add_robot(stage, path: str, y: float):
    prim = stage.DefinePrim(path, "Xform")
    prim.GetReferences().AddReference(str(ROBOT_USD).replace("\\", "/"))
    vset = prim.GetVariantSets().GetVariantSet("Physics")
    if vset and "physx" in vset.GetVariantNames():
        vset.SetVariantSelection("physx")
    UsdGeom.XformCommonAPI(prim).SetTranslate(Gf.Vec3d(0.0, y, 0.0))
    for child in _descendants(prim):
        if child.HasAPI(UsdPhysics.ArticulationRootAPI):
            art = PhysxSchema.PhysxArticulationAPI.Apply(child)
            art.CreateEnabledSelfCollisionsAttr(cfg.SELF_COLLISIONS)
            art.CreateSolverPositionIterationCountAttr(cfg.SOLVER_POSITION_ITERATIONS)
            art.CreateSolverVelocityIterationCountAttr(cfg.SOLVER_VELOCITY_ITERATIONS)
        if child.HasAPI(UsdPhysics.RigidBodyAPI):
            PhysxSchema.PhysxRigidBodyAPI.Apply(child).CreateMaxDepenetrationVelocityAttr(cfg.MAX_DEPENETRATION_VELOCITY)
        if child.IsA(UsdPhysics.RevoluteJoint) and child.GetName() in cfg.JOINT_NAMES:
            _set_drive(child, child.GetName())


def _descendants(prim):
    from pxr import Usd

    return [p for p in Usd.PrimRange(prim) if p != prim]


async def build_scene(num_envs: int = NUM_ENVS):
    """Create a new stage with num_envs SO101 arms, start the simulation and set up `lab`."""
    global lab
    import isaacsim.core.experimental.utils.stage as stage_utils
    from isaacsim.core.experimental.objects import GroundPlane
    from isaacsim.core.experimental.prims import Articulation
    from isaacsim.core.simulation_manager import SimulationEvent, SimulationManager

    app = omni.kit.app.get_app()
    timeline = omni.timeline.get_timeline_interface()
    if lab is not None:
        lab.close()
        lab = None
    if not ROBOT_USD.exists():
        raise FileNotFoundError(f"SO101 robot USD not found: {ROBOT_USD}")
    print(f"[so101_scene] building the scene: {num_envs} SO101 arm(s)...")

    timeline.stop()
    await stage_utils.create_new_stage_async()
    stage = omni.usd.get_context().get_stage()
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    UsdGeom.Xform.Define(stage, "/World")
    stage.SetDefaultPrim(stage.GetPrimAtPath("/World"))

    # Physics: gravity, 60 steps per second, TGS solver (Isaac Lab's defaults).
    scene = UsdPhysics.Scene.Define(stage, "/World/PhysicsScene")
    scene.CreateGravityDirectionAttr(Gf.Vec3f(0.0, 0.0, -1.0))
    scene.CreateGravityMagnitudeAttr(9.81)
    physx = PhysxSchema.PhysxSceneAPI.Apply(scene.GetPrim())
    physx.CreateTimeStepsPerSecondAttr(round(1.0 / PHYSICS_DT))
    physx.CreateSolverTypeAttr("TGS")
    timeline.set_time_codes_per_second(round(1.0 / PHYSICS_DT))

    GroundPlane("/World/GroundPlane", sizes=20.0, positions=[0.0, 0.0, GROUND_Z])
    dome = UsdLux.DomeLight.Define(stage, "/World/DomeLight")
    dome.CreateIntensityAttr(1000.0)
    sun = UsdLux.DistantLight.Define(stage, "/World/SunLight")
    sun.CreateIntensityAttr(2500.0)
    UsdGeom.XformCommonAPI(sun.GetPrim()).SetRotate(Gf.Vec3f(40.0, 0.0, 30.0))

    # The arms, one per env, side by side along y.
    for i in range(num_envs):
        _add_robot(stage, f"/World/envs/env_{i}/Robot", y=(i - (num_envs - 1) / 2) * ENV_SPACING)
    for _ in range(5):
        await app.next_update_async()

    SimulationManager.set_device(PHYSICS_DEVICE)
    timeline.play()
    for _ in range(5):
        await app.next_update_async()

    robots = Articulation("/World/envs/env_.*/Robot")
    new_lab = SO101Lab(robots, num_envs)
    # Write the drive settings again through the physics API (rad units), so the
    # running sim matches so101_robot_cfg.py exactly.
    robots.set_dof_gains(new_lab.stiffness.astype(np.float32), new_lab.damping.astype(np.float32))
    robots.set_dof_max_efforts(np.tile(new_lab.effort_limits, (num_envs, 1)).astype(np.float32))
    robots.set_dof_max_velocities(np.tile(new_lab.velocity_limits, (num_envs, 1)).astype(np.float32))
    new_lab.reset()
    new_lab._callback_id = SimulationManager.register_callback(
        new_lab._on_physics_step, event=SimulationEvent.PHYSICS_POST_STEP
    )
    new_lab.ready = True
    lab = new_lab

    # Point the viewport camera at the arms.
    try:
        from isaacsim.core.rendering_manager import ViewportManager

        ViewportManager.set_camera_view("/OmniverseKit_Persp", eye=[0.9, -0.9, 0.6], target=[0.0, 0.0, 0.15])
    except Exception as ex:  # cosmetic only
        print(f"[so101_scene] could not move the camera: {ex!r}")

    print(f"[so101_scene] SO101 scene ready: {num_envs} arm(s), joints {', '.join(lab.joint_names)}")
    return lab
