#!/usr/bin/env python3
"""Teleoperate the SO-101 vials scene from a Meta Quest 3 and record LeRobot data.

Runs under Isaac Sim's Python (``run_so101_vr.bat``).  It reuses
``so101_teleop.py`` unchanged (scene, cameras, grasp assist, success check,
recorder, keyboard) and replaces only the input:

    Quest 3 --WebSocket--> so101_vr_bridge.py --UDP :5017--> this script
                                              <--status----

The bridge sends the controller motion since the grip was squeezed; this
script turns it into a gripper-tip target and solves the four arm joints with
damped-least-squares IK on the USD kinematics (the same FK the keyboard mode
uses), sets the wrist roll from the controller roll, and the jaw from the
trigger.  The solved joint targets go through the normal command path, so the
dataset is identical in format to leader-arm recordings: action = commanded
joints and state = simulated joints, both in SO-101 leader units.

Own flags (all other flags go to so101_teleop.py):
    --vr-web-port 8443       page + WebSocket port served by the bridge
    --vr-udp-port 5017       bridge -> Isaac Sim command port
    --vr-https               Wi-Fi mode (self-signed HTTPS); default USB mode
    --vr-adb                 run 'adb reverse' for USB mode
    --vr-hand right|left     controller that drives the arm
    --vr-scale 1.0           hand-to-gripper motion scale
    --vr-yaw-offset-deg 0    0: you stand behind the robot; 180: in front
    --vr-min-z 0.015         lowest gripper-tip height (m, table top ~ 0)
    --vr-max-z 0.40          highest gripper-tip height (m)
    --vr-max-reach 0.40      max horizontal tip distance from the base (m)
    --vr-roll-sign auto|1|-1 wrist roll direction (auto: from the USD)
    --vr-mock                bridge plays a scripted controller (no headset)
    --vr-selftest SECONDS    mock run that exits with PASS/FAIL (no recording)
    --vr-selftest-record     with --vr-selftest and the window open: the mock
                             also presses A to record and save one episode
    --no-start-vr-bridge     run so101_vr_bridge.py yourself in another terminal

``--no-follower`` is always added.  ``--headless`` is accepted only with
``--no-recording`` (headless camera capture freezes on Windows, see the guide).
"""

from __future__ import annotations

import argparse
import math
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from so101_vr_protocol import DEFAULT_VR_UDP_PORT, DEFAULT_WEB_PORT  # noqa: E402

VR_BRIDGE_SCRIPT = SCRIPT_DIR / "so101_vr_bridge.py"


def _split_args() -> tuple[argparse.Namespace, list[str]]:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--vr-web-port", type=int, default=DEFAULT_WEB_PORT)
    parser.add_argument("--vr-udp-port", type=int, default=DEFAULT_VR_UDP_PORT)
    parser.add_argument("--vr-https", action="store_true")
    parser.add_argument("--vr-adb", action="store_true")
    parser.add_argument("--vr-hand", choices=("right", "left"), default="right")
    parser.add_argument("--vr-scale", type=float, default=1.0)
    parser.add_argument("--vr-yaw-offset-deg", type=float, default=0.0)
    parser.add_argument("--vr-min-z", type=float, default=0.015)
    parser.add_argument("--vr-max-z", type=float, default=0.40)
    parser.add_argument("--vr-max-reach", type=float, default=0.40)
    parser.add_argument("--vr-roll-sign", default="auto", choices=("auto", "1", "-1"))
    parser.add_argument("--vr-mock", action="store_true")
    parser.add_argument("--vr-selftest", type=float, default=0.0, metavar="SECONDS")
    parser.add_argument("--vr-selftest-record", action="store_true")
    parser.add_argument("--no-start-vr-bridge", action="store_true")
    own, rest = parser.parse_known_args(sys.argv[1:])
    if own.vr_selftest_record and own.vr_selftest <= 0:
        print("[vr-sim] --vr-selftest-record needs --vr-selftest SECONDS", file=sys.stderr)
        raise SystemExit(2)
    if own.vr_selftest > 0:
        own.vr_mock = True
        if not own.vr_selftest_record and "--no-recording" not in rest:
            rest.append("--no-recording")
    for flag in ("--test", "--test-recording", "--auto-record", "--leader-port", "--follower-port"):
        if flag in rest:
            print(f"[vr-sim] {flag} is not used in VR mode", file=sys.stderr)
            raise SystemExit(2)
    if "--headless" in rest and "--no-recording" not in rest:
        print(
            "[vr-sim] --headless records frozen camera frames on Windows. Record "
            "with the Isaac Sim window open, or add --no-recording.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    if "--no-follower" not in rest:
        rest.append("--no-follower")
    return own, rest


OWN_ARGS, TELEOP_ARGS = _split_args()
# so101_teleop.py parses sys.argv and starts Isaac Sim when it is imported.
sys.argv = [str(SCRIPT_DIR / "so101_teleop.py"), *TELEOP_ARGS]

import numpy as np  # noqa: E402

import so101_teleop as teleop_module  # noqa: E402
from so101_protocol import SO101_LEADER_JOINTS, rad_to_raw  # noqa: E402
from so101_vr_protocol import (  # noqa: E402
    EVENT_NAMES,
    clamp_workspace,
    decode_command,
    encode_status,
    is_ping,
    solve_tcp_ik,
)

JAW_OPEN_DEG = teleop_module.KEYBOARD_JAW_OPEN_DEG      # 70 deg: trigger released
JAW_CLOSED_DEG = teleop_module.KEYBOARD_JAW_CLOSED_DEG  # 0 deg: trigger fully pressed
MIN_PITCH = math.radians(-85.0)
MAX_PITCH = math.radians(60.0)


class _SelfTestDone(Exception):
    pass


class SO101VRTeleop(teleop_module.SO101Teleop):
    """SO101Teleop driven by a Meta Quest 3 controller through the VR bridge."""

    def __init__(self) -> None:
        self.vr_socket: socket.socket | None = None
        self.vr_peer: tuple[str, int] | None = None
        self.vr_last_sequence = -1
        self.vr_last_packet = 0.0
        self.vr_last_events: dict[str, int] | None = None
        self.vr_pending: list[str] = []
        self.vr_engaged = False
        self.vr_engage_id = -1
        self.vr_anchor = None  # (tip pos, tool pitch, wrist roll, delta0, pitch0, roll0)
        self.vr_q: np.ndarray | None = None
        self.vr_target = np.zeros(3)
        self.vr_ik_error = 0.0
        self.vr_roll_sign = 1.0
        self.vr_status_time = 0.0
        self.selftest_start: float | None = None
        self.selftest_ik_errors: list[float] = []
        self.selftest_track_errors: list[float] = []
        self.selftest_resets = 0
        self.selftest_jaw: list[float] = []
        super().__init__()

    # -- setup ----------------------------------------------------------------
    def setup(self) -> None:
        super().setup()
        if OWN_ARGS.vr_roll_sign == "auto":
            self.vr_roll_sign = self._detect_roll_sign()
        else:
            self.vr_roll_sign = float(OWN_ARGS.vr_roll_sign)
        if not self._ik_validated:
            print(
                "[vr-sim] WARNING: the USD forward kinematics did not match the "
                "physics, so VR arm control is disabled (the jaw still works)."
            )
        print("=" * 76)
        print("  Meta Quest 3 -> Isaac Sim SO-101 (VR teleoperation)")
        print(f"  VR commands: udp://127.0.0.1:{OWN_ARGS.vr_udp_port}")
        print(
            f"  Main hand: {OWN_ARGS.vr_hand}; scale {OWN_ARGS.vr_scale:g}; "
            f"wrist roll sign {self.vr_roll_sign:+.0f}"
        )
        print(
            "  Grip=move  Trigger=jaw  A=record start/stop  B(hold)=reset  "
            "Stick click=precision  Left X(hold)=cancel"
        )
        print("  Keyboard keys (S/R/C/Y...) still work in the Isaac Sim viewport")
        print("=" * 76)

    def _detect_roll_sign(self) -> float:
        """+1 if a positive Wrist_Roll turns the tool clockwise seen from behind."""
        q = self.command_joints[:5].copy()
        _, quat0 = self._fk(q)
        q[4] += 0.1
        _, quat1 = self._fk(q)
        rotate = teleop_module._quaternion_rotate
        direction = rotate(quat0, np.array([0.0, 0.0, -1.0]))
        for axis in (np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0])):
            side0 = rotate(quat0, axis)
            if abs(float(np.dot(side0, direction))) < 0.7:
                side1 = rotate(quat1, axis)
                turn = float(np.dot(np.cross(side0, side1), direction))
                return 1.0 if turn >= 0.0 else -1.0
        return 1.0

    def _start_bridge(self) -> None:
        """Start the VR bridge instead of the leader-arm bridge."""
        self.vr_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.vr_socket.bind(("127.0.0.1", OWN_ARGS.vr_udp_port))
        self.vr_socket.setblocking(False)
        if OWN_ARGS.no_start_vr_bridge:
            print(
                "[vr-sim] Waiting for so101_vr_bridge.py on "
                f"udp://127.0.0.1:{OWN_ARGS.vr_udp_port}"
            )
            return
        python = teleop_module._resolve_leader_python(
            teleop_module.ARGS.leader_python
            if teleop_module.ARGS.leader_python
            else self.config["leader"]["python"]
        )
        if not python.is_file():
            raise FileNotFoundError(f"LeRobot Python was not found: {python}")
        command = [
            str(python),
            str(VR_BRIDGE_SCRIPT),
            "--sim-port", str(OWN_ARGS.vr_udp_port),
            "--web-port", str(OWN_ARGS.vr_web_port),
            "--hand", OWN_ARGS.vr_hand,
            "--scale", str(OWN_ARGS.vr_scale),
            "--yaw-offset-deg", str(OWN_ARGS.vr_yaw_offset_deg),
        ]
        if OWN_ARGS.vr_https:
            command.append("--https")
        if OWN_ARGS.vr_adb:
            command.append("--adb")
        if OWN_ARGS.vr_mock:
            command.append("--mock")
        if OWN_ARGS.vr_selftest_record:
            command.append("--mock-record")
        environment = os.environ.copy()
        # Isaac Sim's Python paths must not leak into the LeRobot venv.
        environment.pop("PYTHONHOME", None)
        environment.pop("PYTHONPATH", None)
        environment["VIRTUAL_ENV"] = str(python.parent.parent)
        environment["PYTHONUNBUFFERED"] = "1"
        self.bridge_process = subprocess.Popen(
            command, cwd=str(teleop_module.PROJECT_ROOT), env=environment
        )

    # -- input ------------------------------------------------------------------
    def _recv_latest(self):
        assert self.vr_socket is not None
        latest = None
        while True:
            try:
                packet, peer = self.vr_socket.recvfrom(65535)
            except (BlockingIOError, ConnectionResetError):
                break
            if is_ping(packet):
                self.vr_peer = peer  # status only; the arm keeps holding
                continue
            try:
                command = decode_command(packet)
            except (KeyError, TypeError, ValueError) as exc:
                print(f"[vr-warn] Dropping an invalid packet: {exc}")
                continue
            now = time.monotonic()
            restarted = (
                self.vr_last_packet > 0.0
                and now - self.vr_last_packet > self.watchdog_timeout
            )
            if command.sequence <= self.vr_last_sequence and not restarted:
                continue
            self.vr_last_sequence = command.sequence
            self.vr_last_packet = now
            self.vr_peer = peer
            self._collect_events(command.events)
            latest = command
        if latest is None:
            return None
        self.last_sequence = latest.sequence
        self.last_packet_monotonic = time.monotonic()
        self.packet_count += 1
        return self._joint_target_from(latest)

    def _collect_events(self, events: dict[str, int]) -> None:
        """Turn cumulative button counters into one-shot actions."""
        if self.vr_last_events is None:
            self.vr_last_events = dict(events)
            return
        for name in EVENT_NAMES:
            count, seen = int(events.get(name, 0)), self.vr_last_events.get(name, 0)
            if count > seen:
                self.vr_pending.extend([name] * (count - seen))
            self.vr_last_events[name] = count  # also resyncs after a bridge restart

    def _joint_target_from(self, command):
        jaw = math.radians(
            JAW_OPEN_DEG + command.gripper * (JAW_CLOSED_DEG - JAW_OPEN_DEG)
        )
        engaged = (
            command.engaged and command.tracking and self._ik_validated
            and not self.keyboard_mode
        )
        if not engaged:
            # Hold the arm where it is; only the jaw follows the trigger.
            self.vr_anchor = None
            arm = self.command_joints[:5].copy()
        else:
            delta = np.asarray(command.delta_m, dtype=np.float64)
            if self.vr_anchor is None or command.engage_id != self.vr_engage_id:
                q = self.command_joints[:5].copy()
                tip, tilt = self._fk_tcp(q)
                pitch = math.asin(max(-1.0, min(1.0, tilt)))
                self.vr_anchor = (
                    tip, pitch, float(q[4]), delta.copy(), command.pitch_rad, command.roll_rad
                )
                self.vr_q = q
                self.vr_engage_id = command.engage_id
            tip0, pitch0, roll0, delta0, cmd_pitch0, cmd_roll0 = self.vr_anchor
            target = clamp_workspace(
                tip0 + (delta - delta0),
                self._ik_base_pos[:2],
                OWN_ARGS.vr_min_z,
                OWN_ARGS.vr_max_z,
                OWN_ARGS.vr_max_reach,
            )
            pitch = min(MAX_PITCH, max(MIN_PITCH, pitch0 + command.pitch_rad - cmd_pitch0))
            q, error, _tilt_error = solve_tcp_ik(
                self._fk_tcp,
                self.vr_q,
                target,
                math.sin(pitch),
                self.arm_lower,
                self.arm_upper,
            )
            q[4] = float(
                np.clip(
                    roll0 + self.vr_roll_sign * (command.roll_rad - cmd_roll0),
                    self.arm_lower[4],
                    self.arm_upper[4],
                )
            )
            self.vr_q = q
            self.vr_target = target
            self.vr_ik_error = error
            arm = q
        self.vr_engaged = engaged
        joints = np.concatenate((arm, [jaw]))
        raw = np.asarray(
            [rad_to_raw(name, value) for name, value in zip(SO101_LEADER_JOINTS, joints)],
            dtype=np.float64,
        )
        return joints, None, raw

    def _update_command(self, joint_target, follower_positions, leader_raw) -> None:
        super()._update_command(joint_target, follower_positions, leader_raw)
        self.latest_source = "QUEST3" + ("*" if self.vr_engaged else "")

    def _reset_episode(self) -> None:
        super()._reset_episode()
        self.vr_anchor = None
        self.selftest_resets += 1

    # -- buttons, status, self-test ------------------------------------------
    def _handle_keyboard(self) -> None:
        super()._handle_keyboard()
        pending, self.vr_pending = self.vr_pending, []
        for event in pending:
            if event == "record":
                if self.recorder is not None and self.recorder.recording:
                    print("[vr] A pressed: stop and save the episode")
                    self._stop_recording()
                else:
                    print("[vr] A pressed: start recording")
                    self._start_recording()
            elif event == "reset":
                print("[vr] B held: reset and randomise the scene")
                self._reset_episode()
            elif event == "cancel":
                if self.recorder is not None and self.recorder.recording:
                    print("[vr] Left X held: cancel (discard) the episode")
                    self.recorder.cancel()
        self._send_status()
        if OWN_ARGS.vr_selftest > 0:
            self._selftest_step()

    def _send_status(self) -> None:
        now = time.monotonic()
        if self.vr_peer is None or self.vr_socket is None or now - self.vr_status_time < 0.2:
            return
        self.vr_status_time = now
        recorder = self.recorder
        status = {
            "recording": bool(recorder is not None and recorder.recording),
            "episodes_saved": int(getattr(recorder, "completed_episodes", 0) or 0),
            "in_rack": len(self.objects_in_rack),
            "targets": len(self.targets),
            "success": bool(self.episode_success),
            "attached": self.attached_target_name,
            "engaged": self.vr_engaged,
            "mode": "keyboard" if self.keyboard_mode else "vr",
            "ik_err_mm": round(1000.0 * self.vr_ik_error, 2),
        }
        try:
            self.vr_socket.sendto(encode_status(status), self.vr_peer)
        except OSError:
            pass

    def _selftest_step(self) -> None:
        if self.selftest_start is None:
            if self.packet_count == 0:
                return
            self.selftest_start = self.sim_elapsed
            self.selftest_resets = 0
        if self.vr_engaged:
            self.selftest_ik_errors.append(self.vr_ik_error)
            measured = np.asarray(
                self.robot.get_joint_positions(joint_indices=self.arm_indices),
                dtype=np.float64,
            )
            tip, _ = self._fk_tcp(measured)
            self.selftest_track_errors.append(float(np.linalg.norm(tip - self.vr_target)))
            jaw = float(self.robot.get_joint_positions(joint_indices=[self.jaw_index])[0])
            self.selftest_jaw.append(math.degrees(jaw))
        if self.sim_elapsed - self.selftest_start >= OWN_ARGS.vr_selftest:
            raise _SelfTestDone()

    def selftest_report(self) -> bool:
        ik = np.asarray(self.selftest_ik_errors) * 1000.0
        track = np.asarray(self.selftest_track_errors) * 1000.0
        jaw = np.asarray(self.selftest_jaw)
        checks = {
            "packets received": self.packet_count > 100,
            "arm engaged": ik.size > 50,
            "IK error p95 < 5 mm": ik.size > 0 and float(np.percentile(ik, 95)) < 5.0,
            "tracking error median < 25 mm": track.size > 0 and float(np.median(track)) < 25.0,
            "jaw opened and closed": jaw.size > 0 and float(np.ptp(jaw)) > 30.0,
            "B-hold reset received": self.selftest_resets >= 1,
        }
        if OWN_ARGS.vr_selftest_record:
            recorder = self.recorder
            writer_ok = recorder is not None and recorder.finish()
            saved = int(getattr(recorder, "completed_episodes", 0) or 0)
            print(f"[vr-selftest] episodes saved: {saved}; dataset: {self.dataset_root}")
            checks["A-press episode recorded and saved"] = bool(writer_ok and saved >= 1)
        print("=" * 76)
        print(f"[vr-selftest] packets={self.packet_count} engaged_frames={ik.size}")
        if ik.size:
            print(
                f"[vr-selftest] IK error mm: median {np.median(ik):.2f}, "
                f"p95 {np.percentile(ik, 95):.2f}, max {ik.max():.2f}"
            )
            print(
                f"[vr-selftest] arm-to-target mm: median {np.median(track):.1f}, "
                f"p95 {np.percentile(track, 95):.1f}"
            )
            print(f"[vr-selftest] jaw range deg: {jaw.min():.1f} .. {jaw.max():.1f}")
        for name, ok in checks.items():
            print(f"[vr-selftest] {'PASS' if ok else 'FAIL'}  {name}")
        passed = all(checks.values())
        print(f"[vr-selftest] RESULT: {'PASS' if passed else 'FAIL'}")
        print("=" * 76)
        return passed

    def shutdown(self) -> None:
        super().shutdown()
        if self.vr_socket is not None:
            self.vr_socket.close()
            self.vr_socket = None


def main() -> int:
    sim = SO101VRTeleop()
    try:
        sim.setup()
        try:
            return 0 if sim.run() else 2
        except _SelfTestDone:
            return 0 if sim.selftest_report() else 3
    finally:
        sim.shutdown()


if __name__ == "__main__":
    exit_code = 1
    try:
        exit_code = main()
    except KeyboardInterrupt:
        print("\n[stop] Interrupted by user")
        exit_code = 130
    finally:
        teleop_module.simulation_app.close()
    raise SystemExit(exit_code)
