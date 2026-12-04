#!/usr/bin/env python3
"""Pure helpers for Meta Quest 3 (WebXR) -> Isaac Sim SO-101 teleoperation.

Used by both processes, so it imports neither Isaac Sim nor LeRobot:

* ``so101_vr_bridge.py`` (LeRobot venv) turns WebXR controller frames from the
  headset into VR command packets (``VRTeleopMapper``, ``encode_command``).
* ``so101_vr_sim.py`` (Isaac Sim Python) decodes them (``decode_command``) and
  solves the arm joints with ``solve_tcp_ik`` against the USD kinematics.

Frames
------
WebXR reference space (headset): +X right, +Y up, -Z forward (metres).
Isaac Sim world (this scene):    +Z up; the SO-101 reaches toward -Y, and +X is
the operator's left when standing behind the robot (the same convention as
the keyboard mode in so101_teleop.py: W = -Y, A = +X, Up = +Z).

Control is relative ("clutch"): while the grip button is held, the controller's
displacement since the moment it was squeezed moves the gripper tip by the same
amount (times ``scale``).  Releasing the grip freezes the arm, so the operator
can reposition the hand and squeeze again, like lifting a mouse.

VR command packet (bridge -> Isaac Sim, UDP 127.0.0.1:5017, JSON):
    sequence, timestamp   monotonically increasing counter, sender time (s)
    tracking              main controller pose is valid
    engaged               grip held: the arm follows the controller
    engage_id             increments on every new squeeze (new anchor)
    delta_m               tip displacement since the squeeze, Isaac world, m
    pitch_rad             controller pitch change since the squeeze (up +)
    roll_rad              controller roll change since the squeeze
                          (right-hand rule about the pointing direction)
    gripper               0 = open .. 1 = closed (trigger)
    precision             precision mode active (smaller scale)
    events                cumulative counters {"record", "reset", "cancel"}

Status packet (Isaac Sim -> bridge, UDP reply to the sender, JSON):
    recording, episodes_saved, in_rack, targets, success, attached,
    engaged, mode, ik_err_mm
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import Any, Callable, Sequence

import numpy as np


DEFAULT_WEB_PORT = 8443
DEFAULT_VR_UDP_PORT = 5017
PROTOCOL_VERSION = 1
EVENT_NAMES = ("record", "reset", "cancel")

# xr-standard gamepad mapping (Meta Quest Touch Plus controllers)
BUTTON_TRIGGER = 0
BUTTON_SQUEEZE = 1
BUTTON_THUMBSTICK = 3
BUTTON_PRIMARY = 4    # A (right) / X (left)
BUTTON_SECONDARY = 5  # B (right) / Y (left)


# ---------------------------------------------------------------------------
# Small vector helpers.  WebXR quaternions are [x, y, z, w].
# ---------------------------------------------------------------------------

def _finite(value: Any, name: str) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def quat_rotate_xyzw(q: Sequence[float], v: Sequence[float]) -> np.ndarray:
    """Rotate vector v by the [x, y, z, w] quaternion q."""
    x, y, z, w = (float(c) for c in q)
    xyz = np.array([x, y, z], dtype=np.float64)
    v = np.asarray(v, dtype=np.float64)
    return v + 2.0 * np.cross(xyz, np.cross(xyz, v) + w * v)


def quat_multiply_xyzw(a: Sequence[float], b: Sequence[float]) -> np.ndarray:
    ax, ay, az, aw = (float(c) for c in a)
    bx, by, bz, bw = (float(c) for c in b)
    return np.array(
        [
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz,
        ],
        dtype=np.float64,
    )


def quat_axis_angle_xyzw(axis: Sequence[float], angle: float) -> np.ndarray:
    axis = np.asarray(axis, dtype=np.float64)
    axis = axis / np.linalg.norm(axis)
    s = math.sin(0.5 * angle)
    return np.array([axis[0] * s, axis[1] * s, axis[2] * s, math.cos(0.5 * angle)])


def wrap_angle(angle: float) -> float:
    return (angle + math.pi) % (2.0 * math.pi) - math.pi


def heading_yaw(q: Sequence[float]) -> float:
    """Heading of the -Z (forward) axis about +Y; 0 = facing -Z, left turn > 0."""
    forward = quat_rotate_xyzw(q, (0.0, 0.0, -1.0))
    return math.atan2(-forward[0], -forward[2])


def pitch_roll(q: Sequence[float]) -> tuple[float, float]:
    """Pitch (pointing up > 0) and roll (clockwise seen from behind > 0).

    Uses the target-ray frame: -Z is where the controller points.  Roll is
    measured from the "level" right vector, so it is independent of heading.
    """
    forward = quat_rotate_xyzw(q, (0.0, 0.0, -1.0))
    right = quat_rotate_xyzw(q, (1.0, 0.0, 0.0))
    pitch = math.asin(max(-1.0, min(1.0, float(forward[1]))))
    level_right = np.cross(forward, (0.0, 1.0, 0.0))
    norm = float(np.linalg.norm(level_right))
    if norm < 1e-6:  # pointing straight up/down: roll is undefined
        return pitch, 0.0
    level_right /= norm
    roll = math.atan2(
        float(np.dot(forward, np.cross(level_right, right))),
        float(np.dot(level_right, right)),
    )
    return pitch, roll


def xr_delta_to_world(
    delta_xr: Sequence[float], heading: float, yaw_offset: float = 0.0
) -> np.ndarray:
    """Map a WebXR displacement onto the Isaac Sim world frame.

    ``heading`` (rad) is the operator's facing when the grip was squeezed, so
    "forward" is always where the operator was looking.  ``yaw_offset`` turns
    the mapping about +Z: 0 = operator stands behind the robot, pi = operator
    faces the robot from the front.
    """
    dx, dy, dz = (float(v) for v in delta_xr)
    s, c = math.sin(heading), math.cos(heading)
    forward = -dx * s - dz * c
    right = dx * c - dz * s
    up = dy
    so, co = math.sin(yaw_offset), math.cos(yaw_offset)
    robot_forward = np.array([so, -co, 0.0])
    robot_right = np.array([-co, -so, 0.0])
    return forward * robot_forward + right * robot_right + np.array([0.0, 0.0, up])


# ---------------------------------------------------------------------------
# Packets
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class VRCommand:
    sequence: int
    timestamp: float
    tracking: bool
    engaged: bool
    engage_id: int
    delta_m: tuple[float, float, float]
    pitch_rad: float
    roll_rad: float
    gripper: float
    precision: bool
    events: dict[str, int] = field(default_factory=dict)


def encode_command(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, separators=(",", ":")).encode("utf-8")


def decode_command(packet: bytes) -> VRCommand:
    """Validate one VR command packet."""
    payload = json.loads(packet.decode("utf-8"))
    if payload.get("source") != "quest3_webxr":
        raise ValueError("not a VR command packet")
    delta = [_finite(v, "delta_m") for v in payload.get("delta_m", (0, 0, 0))]
    if len(delta) != 3:
        raise ValueError("delta_m must have 3 values")
    events = {
        name: int(payload.get("events", {}).get(name, 0)) for name in EVENT_NAMES
    }
    return VRCommand(
        sequence=int(payload["sequence"]),
        timestamp=_finite(payload["timestamp"], "timestamp"),
        tracking=bool(payload.get("tracking", False)),
        engaged=bool(payload.get("engaged", False)),
        engage_id=int(payload.get("engage_id", 0)),
        delta_m=(delta[0], delta[1], delta[2]),
        pitch_rad=_finite(payload.get("pitch_rad", 0.0), "pitch_rad"),
        roll_rad=_finite(payload.get("roll_rad", 0.0), "roll_rad"),
        gripper=min(1.0, max(0.0, _finite(payload.get("gripper", 0.0), "gripper"))),
        precision=bool(payload.get("precision", False)),
        events=events,
    )


def encode_ping() -> bytes:
    """Bridge -> Isaac Sim keep-alive while no controller data arrives.

    It lets Isaac Sim learn the bridge's address and send status (so the page
    shows "Isaac Sim: idle") before the first controller frame.  It never
    moves the arm or counts as live data.
    """
    return json.dumps({"type": "ping", "source": "quest3_webxr"}, separators=(",", ":")).encode(
        "utf-8"
    )


def is_ping(packet: bytes) -> bool:
    try:
        return json.loads(packet.decode("utf-8")).get("type") == "ping"
    except (ValueError, UnicodeDecodeError, AttributeError):
        return False


def encode_status(status: dict[str, Any]) -> bytes:
    return json.dumps({"type": "sim_status", **status}, separators=(",", ":")).encode(
        "utf-8"
    )


# ---------------------------------------------------------------------------
# Controller -> command mapping (runs in the bridge)
# ---------------------------------------------------------------------------

class VRTeleopMapper:
    """Turn WebXR frames into VR command packets: clutch, scaling, buttons.

    One hand drives the arm ("main", default right):
        grip (hold)          clutch: the gripper tip follows the controller
        trigger              close the jaw (analog)
        A / X (press)        start or stop recording
        B / Y (hold 1 s)     reset and randomise the scene
        thumbstick (click)   precision mode on/off
    The other hand:
        X / A (hold 1 s)     cancel (discard) the current episode
    """

    def __init__(
        self,
        hand: str = "right",
        scale: float = 1.0,
        precision_scale: float = 0.4,
        yaw_offset_deg: float = 0.0,
        hold_s: float = 1.0,
    ) -> None:
        if hand not in ("right", "left"):
            raise ValueError("hand must be 'right' or 'left'")
        self.hand = hand
        self.other = "left" if hand == "right" else "right"
        self.scale = float(scale)
        self.precision_scale = float(precision_scale)
        self.yaw_offset = math.radians(float(yaw_offset_deg))
        self.hold_s = float(hold_s)
        self.sequence = 0
        self.engaged = False
        self.engage_id = 0
        self.precision = False
        self.events = {name: 0 for name in EVENT_NAMES}
        self._anchor_pos: np.ndarray | None = None
        self._anchor_pitch = 0.0
        self._anchor_roll = 0.0
        self._anchor_heading = 0.0
        self._prev_buttons: dict[str, list[bool]] = {"left": [], "right": []}
        self._hold_start: dict[str, float | None] = {}
        self._hold_fired: dict[str, bool] = {}
        self.feedback: list[dict[str, Any]] = []
        self.last_delta = np.zeros(3)
        self.last_gripper = 0.0
        self.tracking = False

    # -- helpers ------------------------------------------------------------
    def _haptic(self, hand: str, intensity: float, ms: int) -> None:
        self.feedback.append(
            {"type": "haptic", "hand": hand, "intensity": intensity, "ms": ms}
        )

    def pop_feedback(self) -> list[dict[str, Any]]:
        result, self.feedback = self.feedback, []
        return result

    @staticmethod
    def _buttons(state: dict[str, Any] | None) -> list[bool]:
        if not state:
            return []
        return [bool(b) for b in state.get("buttons", [])]

    def _pressed(self, hand: str, index: int, buttons: list[bool]) -> bool:
        prev = self._prev_buttons.get(hand, [])
        now = index < len(buttons) and buttons[index]
        before = index < len(prev) and prev[index]
        return now and not before

    def _held(self, key: str, down: bool, now: float) -> bool:
        """True once when a button has been held for hold_s seconds."""
        if not down:
            self._hold_start[key] = None
            self._hold_fired[key] = False
            return False
        if self._hold_start.get(key) is None:
            self._hold_start[key] = now
        if not self._hold_fired.get(key) and now - self._hold_start[key] >= self.hold_s:
            self._hold_fired[key] = True
            return True
        return False

    def _anchor(self, pos: np.ndarray, ray_q, head_q) -> None:
        self.engage_id += 1
        self._anchor_pos = pos.copy()
        self._anchor_pitch, self._anchor_roll = pitch_roll(ray_q)
        self._anchor_heading = heading_yaw(head_q if head_q is not None else ray_q)

    # -- main entry -----------------------------------------------------------
    def update(self, frame: dict[str, Any], now: float) -> dict[str, Any]:
        """One WebXR frame in, one command payload out (always returned)."""
        hands = frame.get("hands") or {}
        main = hands.get(self.hand)
        other = hands.get(self.other)
        head = frame.get("head") or {}
        head_q = head.get("q")
        main_buttons = self._buttons(main)
        other_buttons = self._buttons(other)

        self.tracking = bool(main and main.get("p") and main.get("rq"))
        squeeze = float(main.get("squeeze", 0.0)) if main else 0.0
        trigger = float(main.get("trigger", 0.0)) if main else 0.0

        # Buttons -> events (edge / hold detection)
        if self._pressed(self.hand, BUTTON_PRIMARY, main_buttons):
            self.events["record"] += 1
            self._haptic(self.hand, 0.8, 60)
        if self._held(
            "reset",
            BUTTON_SECONDARY < len(main_buttons) and main_buttons[BUTTON_SECONDARY],
            now,
        ):
            self.events["reset"] += 1
            self._haptic(self.hand, 1.0, 150)
        if self._held(
            "cancel",
            BUTTON_PRIMARY < len(other_buttons) and other_buttons[BUTTON_PRIMARY],
            now,
        ):
            self.events["cancel"] += 1
            self._haptic(self.other, 1.0, 150)
        toggled_precision = self._pressed(self.hand, BUTTON_THUMBSTICK, main_buttons)
        if toggled_precision:
            self.precision = not self.precision
            self._haptic(self.hand, 0.4, 30)
        self._prev_buttons[self.hand] = main_buttons
        self._prev_buttons[self.other] = other_buttons

        # Clutch with hysteresis; lose tracking -> release
        want = squeeze > (0.4 if self.engaged else 0.6)
        engaged = want and self.tracking
        delta = np.zeros(3)
        pitch_d = roll_d = 0.0
        if engaged:
            pos = np.asarray(main["p"], dtype=np.float64)
            ray_q = main["rq"]
            if not self.engaged or toggled_precision or self._anchor_pos is None:
                # New squeeze, or the scale changed: start a new anchor so the
                # arm never jumps.
                self._anchor(pos, ray_q, head_q)
                if not self.engaged:
                    self._haptic(self.hand, 0.3, 20)
            scale = self.precision_scale if self.precision else self.scale
            delta = scale * xr_delta_to_world(
                pos - self._anchor_pos, self._anchor_heading, self.yaw_offset
            )
            pitch, roll = pitch_roll(ray_q)
            pitch_d = pitch - self._anchor_pitch
            roll_d = wrap_angle(roll - self._anchor_roll)
        self.engaged = engaged
        self.last_delta = delta

        gripper = min(1.0, max(0.0, (trigger - 0.05) / 0.9))
        self.last_gripper = gripper
        self.sequence += 1
        return {
            "v": PROTOCOL_VERSION,
            "source": "quest3_webxr",
            "sequence": self.sequence,
            "timestamp": float(now),
            "tracking": self.tracking,
            "engaged": engaged,
            "engage_id": self.engage_id,
            "delta_m": [float(v) for v in delta],
            "pitch_rad": float(pitch_d),
            "roll_rad": float(roll_d),
            "gripper": float(gripper),
            "precision": self.precision,
            "events": dict(self.events),
        }


# ---------------------------------------------------------------------------
# Inverse kinematics (runs in Isaac Sim, with the USD forward kinematics)
# ---------------------------------------------------------------------------

def clamp_workspace(
    target: np.ndarray,
    base_xy: Sequence[float],
    min_z: float,
    max_z: float,
    max_reach: float,
) -> np.ndarray:
    """Keep the tip target above the table and inside a cylinder around the base."""
    result = np.asarray(target, dtype=np.float64).copy()
    result[2] = min(max_z, max(min_z, result[2]))
    offset = result[:2] - np.asarray(base_xy, dtype=np.float64)
    radius = float(np.linalg.norm(offset))
    if radius > max_reach:
        result[:2] = np.asarray(base_xy) + offset * (max_reach / radius)
    return result


def solve_tcp_ik(
    fk_tcp: Callable[[np.ndarray], tuple[np.ndarray, float]],
    q_seed: np.ndarray,
    target_pos: np.ndarray,
    target_tilt: float,
    lower: np.ndarray,
    upper: np.ndarray,
    joint_indices: Sequence[int] = (0, 1, 2, 3),
    iterations: int = 10,
    damping: float = 0.02,
    tilt_weight: float = 0.1,
    max_step_rad: float = 0.2,
    tolerance_m: float = 5e-4,
) -> tuple[np.ndarray, float, float]:
    """Damped-least-squares IK: tool-tip position + tool tilt, 4 joints.

    ``fk_tcp(q)`` returns (tip position, tool-direction z).  The tilt row is
    weighted so 0.1 of tilt error costs about as much as 1 cm of position.
    Returns (joints, position error m, tilt error).
    """
    q = np.asarray(q_seed, dtype=np.float64).copy()
    target_pos = np.asarray(target_pos, dtype=np.float64)
    columns = list(joint_indices)
    epsilon = 1e-4
    pos, tilt = fk_tcp(q)
    for _ in range(iterations):
        error = np.concatenate(
            (target_pos - pos, [tilt_weight * (target_tilt - tilt)])
        )
        if np.linalg.norm(error[:3]) < tolerance_m and abs(error[3]) < tilt_weight * 0.01:
            break
        jacobian = np.zeros((4, len(columns)))
        for column, index in enumerate(columns):
            probe = q.copy()
            probe[index] += epsilon
            probe_pos, probe_tilt = fk_tcp(probe)
            jacobian[:3, column] = (probe_pos - pos) / epsilon
            jacobian[3, column] = tilt_weight * (probe_tilt - tilt) / epsilon
        jt = jacobian.T
        try:
            step = np.linalg.solve(
                jt @ jacobian + (damping ** 2) * np.eye(len(columns)), jt @ error
            )
        except np.linalg.LinAlgError:
            break
        step = np.clip(step, -max_step_rad, max_step_rad)
        for column, index in enumerate(columns):
            q[index] = float(np.clip(q[index] + step[column], lower[index], upper[index]))
        pos, tilt = fk_tcp(q)
    return q, float(np.linalg.norm(target_pos - pos)), float(target_tilt - tilt)


# ---------------------------------------------------------------------------
# Scripted controller motion for tests without a headset
# ---------------------------------------------------------------------------

def mock_frame(t: float, record: bool = False) -> dict[str, Any]:
    """A synthetic WebXR frame: right controller held, slow figure, jaw cycling.

    0-1.5 s idle, then grip held: a 5 cm circle with small up/down and wrist
    motion, trigger cycling every 3 s; B is held from 8.0 s to 9.3 s (one
    reset).  With ``record``, A is also pressed at 2.5 s (start recording) and
    at 7.5 s (stop and save).  Positions are in the WebXR frame around a hand
    at (0.2, 1.0, -0.3).
    """
    home = np.array([0.2, 1.0, -0.3])
    engaged = t >= 1.5
    s = max(0.0, t - 1.5)
    w = 2.0 * math.pi
    offset = np.array(
        [
            0.05 * math.sin(w * s / 6.0),
            0.03 * math.sin(w * s / 4.0),
            0.05 * (1.0 - math.cos(w * s / 6.0)),
        ]
    )
    pitch = 0.25 * math.sin(w * s / 7.0)
    roll = 0.4 * math.sin(w * s / 5.0)
    ray_q = quat_multiply_xyzw(
        quat_axis_angle_xyzw((1, 0, 0), pitch), quat_axis_angle_xyzw((0, 0, 1), -roll)
    )
    trigger = 0.5 * (1.0 - math.cos(w * s / 3.0)) if engaged else 0.0
    press_a = record and (2.5 <= t < 2.7 or 7.5 <= t < 7.7)
    buttons = [trigger > 0.5, engaged, False, False, press_a, 8.0 <= t < 9.3, False]
    return {
        "type": "xr",
        "t": t,
        "head": {"p": [0.0, 1.6, 0.0], "q": [0.0, 0.0, 0.0, 1.0]},
        "hands": {
            "right": {
                "p": [float(v) for v in home + offset],
                "q": [float(v) for v in ray_q],
                "rq": [float(v) for v in ray_q],
                "trigger": trigger,
                "squeeze": 1.0 if engaged else 0.0,
                "buttons": buttons,
                "axes": [0.0, 0.0, 0.0, 0.0],
            }
        },
    }
