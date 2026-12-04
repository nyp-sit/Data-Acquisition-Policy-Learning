#!/usr/bin/env python3
"""Localhost TCP link that streams Isaac Sim observations to a policy process.

Used by ``so101_policy_sim.py`` (Isaac Sim side, server) and
``so101_policy_client.py`` (LeRobot side, client).  Only the standard library,
NumPy and OpenCV are needed, so it imports under both Pythons.

Frame layout: a 4-byte big-endian header length, a UTF-8 JSON header, then
the JPEG bytes of each camera in ``header["images"]`` order, with their byte
counts in ``header["sizes"]``.  Images are JPEG-encoded at the recorder's
quality so the policy sees the same kind of pictures it was trained on.
"""

from __future__ import annotations

import json
import socket
import struct
from typing import Any

import cv2
import numpy as np


DEFAULT_OBS_HOST = "127.0.0.1"
DEFAULT_OBS_PORT = 5016
_HEADER_STRUCT = struct.Struct("!I")


def encode_frame(
    header: dict[str, Any], images: dict[str, np.ndarray], jpeg_quality: int
) -> bytes:
    blobs: list[bytes] = []
    for name, rgb in images.items():
        rgb = np.ascontiguousarray(rgb, dtype=np.uint8)
        ok, buffer = cv2.imencode(
            ".jpg",
            cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR),
            [cv2.IMWRITE_JPEG_QUALITY, int(jpeg_quality)],
        )
        if not ok:
            raise RuntimeError(f"JPEG encoding failed for camera {name}")
        blobs.append(buffer.tobytes())
    header = dict(header)
    header["images"] = list(images.keys())
    header["sizes"] = [len(blob) for blob in blobs]
    header_bytes = json.dumps(header, separators=(",", ":")).encode("utf-8")
    return _HEADER_STRUCT.pack(len(header_bytes)) + header_bytes + b"".join(blobs)


def _recv_exact(sock: socket.socket, size: int) -> bytes:
    chunks: list[bytes] = []
    remaining = size
    while remaining > 0:
        chunk = sock.recv(min(remaining, 1 << 20))
        if not chunk:
            raise ConnectionError("Isaac Sim closed the observation link")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def read_frame(sock: socket.socket) -> tuple[dict[str, Any], dict[str, np.ndarray]]:
    """Block until one observation arrives; return (header, RGB images)."""
    (header_size,) = _HEADER_STRUCT.unpack(_recv_exact(sock, _HEADER_STRUCT.size))
    header = json.loads(_recv_exact(sock, header_size).decode("utf-8"))
    images: dict[str, np.ndarray] = {}
    for name, size in zip(header["images"], header["sizes"]):
        data = np.frombuffer(_recv_exact(sock, int(size)), dtype=np.uint8)
        bgr = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if bgr is None:
            raise ValueError(f"Could not decode the {name} image")
        images[name] = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    return header, images


class ObservationServer:
    """Non-blocking single-client TCP server living inside the Isaac Sim loop."""

    def __init__(self, host: str, port: int, jpeg_quality: int = 92) -> None:
        self.address = (host, int(port))
        self.jpeg_quality = int(jpeg_quality)
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind(self.address)
        self.listener.listen(1)
        self.listener.setblocking(False)
        self.client: socket.socket | None = None

    def poll_client(self) -> bool:
        """Accept a waiting policy client; return True while one is connected."""
        if self.client is not None:
            return True
        try:
            client, address = self.listener.accept()
        except (BlockingIOError, InterruptedError):
            return False
        client.setblocking(True)
        client.settimeout(5.0)
        client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.client = client
        print(f"[policy-obs] Policy client connected from {address[0]}:{address[1]}")
        return True

    def send(self, header: dict[str, Any], images: dict[str, np.ndarray]) -> None:
        if self.client is None:
            return
        frame = encode_frame(header, images, self.jpeg_quality)
        try:
            self.client.sendall(frame)
        except OSError as exc:
            print(f"[policy-obs] Policy client disconnected ({exc}); waiting for a new one")
            self._drop_client()

    def _drop_client(self) -> None:
        if self.client is not None:
            try:
                self.client.close()
            except OSError:
                pass
        self.client = None

    def close(self) -> None:
        self._drop_client()
        try:
            self.listener.close()
        except OSError:
            pass
