#!/usr/bin/env python3
"""Drive the simulated SO-ARM101 with a trained LeRobot policy (for example ACT).

Runs in the LeRobot venv while ``run_so101_policy.bat`` runs Isaac Sim:

    1. receive state + front/external images from Isaac Sim (TCP :5016)
    2. run the policy with the processors saved next to its weights
    3. send the action to Isaac Sim as a leader packet (UDP :5015)

The policy's action is in the same raw leader units as the dataset's
``action`` column, so it is sent exactly like ``replay_episode_so101.py``
sends recorded actions.  When Isaac Sim reports a reset (R key), the policy's
internal action queue is cleared.

Example:
    python scripts\\so101_policy_client.py ^
        --policy-path ..\\rebot_lerobot\\outputs\\train\\act_gpu_test\\checkpoints\\last\\pretrained_model
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
import time
from pathlib import Path

import numpy as np
import torch

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from lerobot.configs.policies import PreTrainedConfig  # noqa: E402
from lerobot.policies.factory import get_policy_class, make_pre_post_processors  # noqa: E402
from lerobot.policies.utils import prepare_observation_for_inference  # noqa: E402

from so101_obs_link import DEFAULT_OBS_HOST, DEFAULT_OBS_PORT, read_frame  # noqa: E402
from so101_protocol import (  # noqa: E402
    SO101_LEADER_JOINTS,
    encode_payload,
    leader_action_to_payload,
)

DEFAULT_CONFIG = PROJECT_ROOT / "config" / "teleop_config_so101.json"
CAMERA_KEYS = {
    "front": "observation.images.front",
    "external": "observation.images.external",
}


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--policy-path",
        type=Path,
        required=True,
        help="Folder with config.json and model.safetensors, e.g. "
        "outputs/train/<run>/checkpoints/last/pretrained_model",
    )
    parser.add_argument("--device", default=None, help="cuda or cpu (default: cuda if available)")
    parser.add_argument("--obs-host", default=DEFAULT_OBS_HOST)
    parser.add_argument("--obs-port", type=int, default=DEFAULT_OBS_PORT)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--task", default=None, help="Task text (default: the one Isaac Sim sends)")
    parser.add_argument(
        "--max-seconds",
        type=float,
        default=0.0,
        help="Stop after this many simulated seconds per episode (0 = run until Ctrl+C)",
    )
    return parser.parse_args()


def _connect(host: str, port: int) -> socket.socket:
    print(f"[policy] Connecting to Isaac Sim at tcp://{host}:{port} ...")
    while True:
        try:
            sock = socket.create_connection((host, port), timeout=5.0)
        except OSError:
            time.sleep(1.0)
            continue
        sock.settimeout(30.0)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        print("[policy] Connected")
        return sock


def _load_policy(path: Path, device: str):
    path = path.resolve()
    if not (path / "config.json").is_file():
        raise FileNotFoundError(
            f"No config.json in {path}. Point --policy-path at a "
            "checkpoints\\<step>\\pretrained_model folder."
        )
    config = PreTrainedConfig.from_pretrained(path)
    config.pretrained_path = path
    config.device = device
    policy = get_policy_class(config.type).from_pretrained(path, config=config)
    policy.to(device)
    policy.eval()
    preprocessor, postprocessor = make_pre_post_processors(
        policy_cfg=config,
        pretrained_path=path,
        preprocessor_overrides={"device_processor": {"device": device}},
    )
    expected_images = sorted(k for k in config.input_features if k.startswith("observation.images."))
    missing = [k for k in expected_images if k not in CAMERA_KEYS.values()]
    if missing:
        raise ValueError(f"The policy expects cameras this scene does not send: {missing}")
    print(
        f"[policy] Loaded {config.type} from {path} on {device}; "
        f"inputs={sorted(config.input_features)}"
    )
    return policy, preprocessor, postprocessor


def main() -> int:
    args = _parse_args()
    device = args.device or ("cuda" if torch.cuda.is_available() else "cpu")
    policy, preprocessor, postprocessor = _load_policy(args.policy_path, device)

    config = json.loads(args.config.read_text(encoding="utf-8"))
    udp_target = (str(config["udp"]["host"]), int(config["udp"]["port"]))
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock = _connect(args.obs_host, args.obs_port)

    sequence = 0
    episode = None
    episode_start = 0.0
    last_report = 0.0
    steps = 0
    infer_ms = 0.0
    try:
        while True:
            header, images = read_frame(sock)
            if header["episode"] != episode:
                policy.reset()
                episode = header["episode"]
                episode_start = float(header["sim_time"])
                print(f"[policy] Episode {episode} started: policy state reset")
            if args.max_seconds and header["sim_time"] - episode_start > args.max_seconds:
                continue

            observation = {
                "observation.state": np.asarray(header["state"], dtype=np.float32),
                CAMERA_KEYS["front"]: images["front"],
                CAMERA_KEYS["external"]: images["external"],
            }
            started = time.perf_counter()
            batch = prepare_observation_for_inference(
                observation,
                torch.device(device),
                task=args.task or header.get("task", ""),
                robot_type="so101_follower",
            )
            batch = preprocessor(batch)
            with torch.inference_mode():
                action = policy.select_action(batch)
            action = postprocessor(action)
            values = action.squeeze(0).detach().to("cpu").numpy().astype(np.float64)
            infer_ms += (time.perf_counter() - started) * 1000.0
            steps += 1

            payload = leader_action_to_payload(
                {f"{name}.pos": float(v) for name, v in zip(SO101_LEADER_JOINTS, values)},
                sequence=sequence,
                timestamp=time.time(),
            )
            payload["source"] = "policy"
            udp.sendto(encode_payload(payload), udp_target)
            sequence += 1

            now = time.monotonic()
            if now - last_report >= 1.0:
                print(
                    f"[policy] ep={episode} t={header['sim_time'] - episode_start:5.1f}s "
                    f"in_rack={header['in_rack']}/{header['targets']} "
                    f"success={header['success']} "
                    f"action={np.round(values, 1).tolist()} "
                    f"infer={infer_ms / max(steps, 1):.1f}ms"
                )
                last_report, steps, infer_ms = now, 0, 0.0
    except (ConnectionError, socket.timeout) as exc:
        print(f"[policy] Stopped: {exc}")
    except KeyboardInterrupt:
        print("\n[policy] Stopped by user")
    finally:
        sock.close()
        udp.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
