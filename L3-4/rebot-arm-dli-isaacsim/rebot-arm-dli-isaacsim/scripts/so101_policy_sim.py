#!/usr/bin/env python3
"""Run the SO-101 vials scene as a closed-loop environment for a trained policy.

Runs under Isaac Sim's Python (``run_so101_policy.bat``).  It reuses
``so101_teleop.py`` unchanged: the scene, cameras, grasp assist, reset (R)
and UDP command receiver all come from there.  This wrapper only adds an
observation stream:

    Isaac Sim --(TCP :5016, state + front/external JPEG at 30 FPS)--> policy
    policy    --(UDP :5015, the same packets as the leader bridge)--> Isaac Sim

The policy side is ``so101_policy_client.py`` in the LeRobot venv.

Extra flags (all other flags go to so101_teleop.py):
    --obs-host 127.0.0.1   address the observation server listens on
    --obs-port 5016        TCP port for the policy client
    --obs-fps 30           observation rate in simulated seconds (default:
                           the recording FPS, which the policy was trained at)

``--no-start-bridge`` and ``--no-recording`` are always added: the policy, not
a leader arm, drives the arm.  ``--headless`` is refused because headless
camera capture returns frozen frames on Windows/Isaac Sim 6.2.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from so101_obs_link import DEFAULT_OBS_HOST, DEFAULT_OBS_PORT  # noqa: E402


def _split_args() -> tuple[argparse.Namespace, list[str]]:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--obs-host", default=DEFAULT_OBS_HOST)
    parser.add_argument("--obs-port", type=int, default=DEFAULT_OBS_PORT)
    parser.add_argument("--obs-fps", type=float, default=None)
    own, rest = parser.parse_known_args(sys.argv[1:])
    if "--headless" in rest or "--test" in rest:
        print(
            "[policy-sim] --headless and --test are not supported: run with the "
            "Isaac Sim window open so the cameras render every frame.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    for flag in ("--no-start-bridge", "--no-recording"):
        if flag not in rest:
            rest.append(flag)
    return own, rest


OWN_ARGS, TELEOP_ARGS = _split_args()
# so101_teleop.py parses sys.argv and starts Isaac Sim when it is imported.
sys.argv = [str(SCRIPT_DIR / "so101_teleop.py"), *TELEOP_ARGS]

import numpy as np  # noqa: E402

import so101_teleop as teleop_module  # noqa: E402
from so101_obs_link import ObservationServer  # noqa: E402


class SO101PolicySim(teleop_module.SO101Teleop):
    """SO101Teleop plus a TCP observation stream for an external policy."""

    def __init__(self) -> None:
        self.obs_server: ObservationServer | None = None
        self.next_obs_time = 0.0
        self.obs_sequence = 0
        self.reset_count = 0
        super().__init__()
        self.obs_period = 1.0 / float(OWN_ARGS.obs_fps or self.record_fps)

    def setup(self) -> None:
        super().setup()
        jpeg_quality = int(self.dr_config["recording"].get("jpeg_quality", 92))
        self.obs_server = ObservationServer(
            OWN_ARGS.obs_host, OWN_ARGS.obs_port, jpeg_quality=jpeg_quality
        )
        print(
            f"[policy-sim] Waiting for the policy client on "
            f"tcp://{OWN_ARGS.obs_host}:{OWN_ARGS.obs_port}; observations at "
            f"{1.0 / self.obs_period:g} FPS. Press R in the viewport to reset "
            "and randomize the vials."
        )

    def _reset_episode(self) -> None:
        super()._reset_episode()
        self.reset_count += 1

    def _capture_record_frame(self) -> None:
        # Called once per physics step in SO101Teleop.run(), after the step.
        super()._capture_record_frame()
        self._publish_observation()

    def _publish_observation(self) -> None:
        server = self.obs_server
        if server is None or not server.poll_client():
            return
        if self.sim_elapsed + 1e-9 < self.next_obs_time:
            return
        self.next_obs_time = self.sim_elapsed + self.obs_period
        front = np.asarray(self.front_camera.get_rgba())
        external = np.asarray(self.external_camera.get_rgba())
        if front.size == 0 or external.size == 0:
            return
        header = {
            "sequence": self.obs_sequence,
            "sim_time": float(self.sim_elapsed),
            "episode": int(self.reset_count),
            "state": [float(v) for v in self._follower_state_vector()],
            "task": str(self.task_name),
            "in_rack": len(getattr(self, "objects_in_rack", ()) or ()),
            "targets": len(getattr(self, "targets", {}) or {}),
            "success": bool(getattr(self, "episode_success", False)),
        }
        server.send(
            header,
            {"front": front[:, :, :3], "external": external[:, :, :3]},
        )
        self.obs_sequence += 1

    def shutdown(self) -> None:
        if self.obs_server is not None:
            self.obs_server.close()
            self.obs_server = None
        super().shutdown()


def main() -> int:
    sim = SO101PolicySim()
    try:
        sim.setup()
        return 0 if sim.run() else 2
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
