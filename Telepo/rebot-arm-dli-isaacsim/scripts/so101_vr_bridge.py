#!/usr/bin/env python3
"""Meta Quest 3 -> Isaac Sim bridge for SO-101 teleoperation (LeRobot venv).

The VR counterpart of ``so101_leader_bridge.py``:

    Quest 3 browser (WebXR page) --WebSocket--> this bridge --UDP :5017--> Isaac Sim
                                 <--haptics/status--         <--status--

* Serves ``scripts/vr/so101_vr.html`` and its WebSocket (``/ws``) on one port
  (default 8443).  Open it in the Quest Browser:
    - USB cable:  ``adb reverse tcp:8443 tcp:8443``, then http://localhost:8443
      (``--adb`` runs the adb command for you)
    - Wi-Fi:      ``--https``, then https://<PC IP>:8443 (self-signed certificate,
      made once with OpenSSL from Git for Windows)
* Converts each controller frame to a VR command packet (``VRTeleopMapper``)
  and sends it at ``--send-hz`` to so101_vr_sim.py, which solves the arm IK.
* Forwards Isaac Sim's status (recording, vials in rack) and haptic pulses
  back to the headset.

Needs only ``websockets`` and ``numpy`` (both already in the LeRobot venv).
``--mock`` replays a scripted controller motion without a headset.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from http import HTTPStatus
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from so101_vr_protocol import (  # noqa: E402
    DEFAULT_VR_UDP_PORT,
    DEFAULT_WEB_PORT,
    VRTeleopMapper,
    encode_command,
    encode_ping,
    mock_frame,
)

PAGE_PATH = SCRIPT_DIR / "vr" / "so101_vr.html"
CERT_DIR = Path.home() / ".so101_vr"
GIT_OPENSSL = Path(r"C:\Program Files\Git\usr\bin\openssl.exe")
FRAME_STALE_S = 0.3


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--bind", default="0.0.0.0", help="Web server address")
    parser.add_argument("--web-port", type=int, default=DEFAULT_WEB_PORT)
    parser.add_argument("--sim-host", default="127.0.0.1")
    parser.add_argument("--sim-port", type=int, default=DEFAULT_VR_UDP_PORT)
    parser.add_argument("--send-hz", type=float, default=60.0)
    parser.add_argument("--hand", choices=("right", "left"), default="right")
    parser.add_argument("--scale", type=float, default=1.0, help="Hand-to-gripper motion scale")
    parser.add_argument("--precision-scale", type=float, default=0.4)
    parser.add_argument(
        "--yaw-offset-deg",
        type=float,
        default=0.0,
        help="0 = you stand behind the robot; 180 = you face it from the front",
    )
    parser.add_argument("--https", action="store_true", help="Serve HTTPS (Wi-Fi mode)")
    parser.add_argument("--cert", type=Path, default=CERT_DIR / "cert.pem")
    parser.add_argument("--key", type=Path, default=CERT_DIR / "key.pem")
    parser.add_argument("--adb", action="store_true", help="Run 'adb reverse' for USB mode")
    parser.add_argument("--mock", action="store_true", help="Scripted controller, no headset")
    parser.add_argument(
        "--mock-record", action="store_true", help="With --mock: press A at 2.5 s and 7.5 s"
    )
    return parser.parse_args()


def lan_ip() -> str:
    """The PC's address on the local network (no packet is sent)."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("10.255.255.255", 1))
        return probe.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        probe.close()


def ensure_certificate(cert: Path, key: Path, ip: str) -> None:
    """Create a self-signed certificate for the Wi-Fi (HTTPS) mode, once."""
    if cert.is_file() and key.is_file():
        return
    openssl = shutil.which("openssl") or (str(GIT_OPENSSL) if GIT_OPENSSL.is_file() else None)
    if openssl is None:
        raise SystemExit(
            "[vr-bridge] OpenSSL was not found. Install Git for Windows, or pass "
            "--cert and --key for an existing certificate."
        )
    cert.parent.mkdir(parents=True, exist_ok=True)
    # A config file avoids '/CN=...' arguments, which MSYS tools may rewrite.
    config = (
        "[req]\nprompt = no\ndistinguished_name = dn\nx509_extensions = ext\n"
        "[dn]\nCN = so101-vr-bridge\n"
        f"[ext]\nsubjectAltName = IP:{ip},IP:127.0.0.1,DNS:localhost\n"
        "basicConstraints = CA:FALSE\nkeyUsage = digitalSignature, keyEncipherment\n"
        "extendedKeyUsage = serverAuth\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / "openssl.cnf"
        config_path.write_text(config, encoding="ascii")
        subprocess.run(
            [
                openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-sha256",
                "-days", "825",
                "-keyout", key.as_posix(), "-out", cert.as_posix(),
                "-config", config_path.as_posix(),
            ],
            check=True,
            capture_output=True,
        )
    print(f"[vr-bridge] Created a self-signed certificate for {ip}: {cert}")


def run_adb_reverse(port: int) -> None:
    adb = shutil.which("adb")
    if adb is None:
        print("[vr-bridge] adb was not found on PATH; skipping 'adb reverse' (see guide step 3.3)")
        return
    result = subprocess.run(
        [adb, "reverse", f"tcp:{port}", f"tcp:{port}"], capture_output=True, text=True
    )
    if result.returncode == 0:
        print(f"[vr-bridge] adb reverse tcp:{port} -> PC tcp:{port} is active")
    else:
        print(
            "[vr-bridge] adb reverse failed (is the headset connected and USB "
            f"debugging allowed?): {(result.stderr or result.stdout).strip()}"
        )


class Bridge:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.mapper = VRTeleopMapper(
            hand=args.hand,
            scale=args.scale,
            precision_scale=args.precision_scale,
            yaw_offset_deg=args.yaw_offset_deg,
        )
        self.clients: set[Any] = set()
        self.latest_frame: dict[str, Any] | None = None
        self.latest_frame_time = 0.0
        self.frames_received = 0
        self.packets_sent = 0
        self.sim_status: dict[str, Any] = {}
        self.sim_status_time = 0.0
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp.bind(("127.0.0.1", 0))
        self.udp.setblocking(False)
        self.page = PAGE_PATH.read_bytes() if PAGE_PATH.is_file() else b""
        self.start_time = time.monotonic()

    # -- web ----------------------------------------------------------------
    def process_request(self, connection, request):
        """Serve the page for plain GETs; let /ws continue as a WebSocket."""
        path = request.path.split("?", 1)[0]
        if path == "/ws":
            return None
        if path in ("/", "/index.html"):
            response = connection.respond(HTTPStatus.OK, "")
            response.body = self.page
            del response.headers["Content-Type"]
            del response.headers["Content-Length"]
            response.headers["Content-Type"] = "text/html; charset=utf-8"
            response.headers["Content-Length"] = str(len(self.page))
            response.headers["Cache-Control"] = "no-store"
            return response
        return connection.respond(HTTPStatus.NOT_FOUND, "Not found\n")

    async def handle_client(self, websocket) -> None:
        self.clients.add(websocket)
        peer = getattr(websocket, "remote_address", None)
        print(f"[vr-bridge] Headset connected from {peer}")
        try:
            async for message in websocket:
                try:
                    data = json.loads(message)
                except (TypeError, ValueError):
                    continue
                kind = data.get("type")
                if kind == "xr":
                    self.latest_frame = data
                    self.latest_frame_time = time.monotonic()
                    self.frames_received += 1
                elif kind == "hello":
                    print(f"[vr-bridge] Page: {data.get('agent', '?')}")
                elif kind == "session":
                    print(f"[vr-bridge] XR session {data.get('state')} ({data.get('mode', '')})")
        except Exception as exc:  # connection dropped
            print(f"[vr-bridge] Connection closed: {type(exc).__name__}")
        finally:
            self.clients.discard(websocket)
            print("[vr-bridge] Headset disconnected; the simulated arm holds its pose")

    async def broadcast(self, message: dict[str, Any]) -> None:
        if not self.clients:
            return
        text = json.dumps(message, separators=(",", ":"))
        for client in list(self.clients):
            try:
                await client.send(text)
            except Exception:
                self.clients.discard(client)

    # -- control loop -------------------------------------------------------
    def _poll_sim_status(self) -> None:
        while True:
            try:
                packet, _ = self.udp.recvfrom(65535)
            except (BlockingIOError, ConnectionResetError):
                return
            try:
                status = json.loads(packet.decode("utf-8"))
            except ValueError:
                continue
            if status.get("type") == "sim_status":
                self.sim_status = status
                self.sim_status_time = time.monotonic()

    async def control_loop(self) -> None:
        period = 1.0 / self.args.send_hz
        next_tick = time.monotonic()
        last_report = next_tick
        last_status_push = next_tick
        sent_since_report = 0
        last_ping = 0.0
        while True:
            now = time.monotonic()
            frame = None
            if self.args.mock:
                frame = mock_frame(now - self.start_time, record=self.args.mock_record)
            elif self.latest_frame is not None and now - self.latest_frame_time < FRAME_STALE_S:
                frame = self.latest_frame
            if frame is not None:
                payload = self.mapper.update(frame, now)
                try:
                    self.udp.sendto(
                        encode_command(payload), (self.args.sim_host, self.args.sim_port)
                    )
                    self.packets_sent += 1
                    sent_since_report += 1
                except OSError as exc:
                    print(f"[vr-bridge] UDP send failed: {exc}")
                for feedback in self.mapper.pop_feedback():
                    await self.broadcast(feedback)
            elif now - last_ping >= 0.5:
                # No controller data: keep Isaac Sim's status flowing anyway.
                try:
                    self.udp.sendto(encode_ping(), (self.args.sim_host, self.args.sim_port))
                except OSError:
                    pass
                last_ping = now
            self._poll_sim_status()

            if now - last_status_push >= 0.2:
                sim_age = now - self.sim_status_time if self.sim_status_time else None
                await self.broadcast(
                    {
                        "type": "status",
                        "sim_online": sim_age is not None and sim_age < 1.0,
                        "sim": self.sim_status,
                        "tracking": self.mapper.tracking,
                        "engaged": self.mapper.engaged,
                        "precision": self.mapper.precision,
                        "gripper": round(self.mapper.last_gripper, 2),
                        "hand": self.mapper.hand,
                    }
                )
                last_status_push = now

            if now - last_report >= 1.0:
                sim = self.sim_status
                sim_text = (
                    f"sim={'REC' if sim.get('recording') else 'idle'} "
                    f"saved={sim.get('episodes_saved', 0)} "
                    f"in_rack={sim.get('in_rack', 0)}/{sim.get('targets', 0)} "
                    f"ik_err={sim.get('ik_err_mm', 0.0):.1f}mm"
                    if self.sim_status_time and now - self.sim_status_time < 1.0
                    else "sim=offline"
                )
                d = self.mapper.last_delta
                print(
                    f"[vr-bridge] {'mock' if self.args.mock else f'clients={len(self.clients)}'} "
                    f"tracking={'yes' if self.mapper.tracking else 'no'} "
                    f"engaged={'yes' if self.mapper.engaged else 'no'} "
                    f"delta_cm=({100 * d[0]:+.1f},{100 * d[1]:+.1f},{100 * d[2]:+.1f}) "
                    f"grip={self.mapper.last_gripper:.2f} "
                    f"precision={'on' if self.mapper.precision else 'off'} "
                    f"sent={sent_since_report}/s {sim_text}",
                    flush=True,
                )
                sent_since_report = 0
                last_report = now

            next_tick += period
            delay = next_tick - time.monotonic()
            if delay < -0.5:
                next_tick = time.monotonic()
            await asyncio.sleep(max(0.0, delay))


async def main_async(args: argparse.Namespace) -> None:
    bridge = Bridge(args)
    print(
        f"[vr-bridge] Sending VR commands to udp://{args.sim_host}:{args.sim_port} "
        f"at {args.send_hz:g} Hz; main hand: {args.hand}"
    )
    if args.mock:
        print("[vr-bridge] MOCK mode: scripted controller motion, no headset needed")
        await bridge.control_loop()
        return

    from websockets.asyncio.server import serve

    if not bridge.page:
        raise SystemExit(f"[vr-bridge] WebXR page not found: {PAGE_PATH}")
    ssl_context = None
    ip = lan_ip()
    if args.https:
        ensure_certificate(args.cert, args.key, ip)
        ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ssl_context.load_cert_chain(args.cert, args.key)
    if args.adb:
        run_adb_reverse(args.web_port)

    async with serve(
        bridge.handle_client,
        args.bind,
        args.web_port,
        ssl=ssl_context,
        process_request=bridge.process_request,
        max_size=2**20,
        ping_interval=5,
        ping_timeout=10,
    ):
        print("=" * 76)
        print("  Meta Quest 3 -> Isaac Sim: open this page in the Quest Browser")
        if args.https:
            print(f"    Wi-Fi : https://{ip}:{args.web_port}   (accept the certificate warning once)")
        else:
            print(f"    USB   : http://localhost:{args.web_port}   (after: adb reverse tcp:{args.web_port} tcp:{args.web_port})")
            print(f"    (Wi-Fi needs --https: https://{ip}:{args.web_port})")
        print("  Then press 'Enter VR' and hold the right grip button to move the arm.")
        print("=" * 76, flush=True)
        await bridge.control_loop()


def main() -> int:
    args = _parse_args()
    try:
        asyncio.run(main_async(args))
    except KeyboardInterrupt:
        print("\n[vr-bridge] Stopped")
    except OSError as exc:
        print(f"[vr-bridge] {exc} (is another bridge already using port {args.web_port}?)")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
