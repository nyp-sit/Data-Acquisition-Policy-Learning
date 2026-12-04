"""Run Python code inside the live Isaac Sim process (Lab 1a, Terminal 2).

Talks to Isaac Sim 6.2's `isaacsim.code_editor.python_server` extension, which
listens on 127.0.0.1:8226, executes the code it receives in the Kit Python scope
(state persists between calls, top-level `await` works) and replies with JSON.
.\\lab_1a\\tool\\launch_live_sim.ps1 starts Isaac Sim with that extension enabled.

Stdlib only -- any Python can run this client.

Run from your working folder (the folder that contains lab_1a):
    & $py .\\lab_1a\\tool\\sim_exec.py --ping
    & $py .\\lab_1a\\tool\\sim_exec.py .\\lab_1a\\tool\\arm_forward_back.py
    & $py .\\lab_1a\\tool\\sim_exec.py -c "print_joints()"
    "print(1+1)" | & $py .\\lab_1a\\tool\\sim_exec.py -

When it sends a file, it first sets __file__ in the sim to that file's full
path. The sim receives the program as text, so this is how the lab programs
find their lab_1a folder (and its logs\\ folder) wherever lab_1a was copied to.
"""

import argparse
import json
import os
import socket
import sys


def send(code: str, host: str, port: int, timeout: float) -> dict:
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.sendall(code.encode("utf-8"))
        # Isaac Sim 6.2's server collects the whole program and only runs it once
        # the client signals "no more data" (a TCP half-close). Without this the
        # server keeps waiting and the call times out.
        sock.shutdown(socket.SHUT_WR)
        chunks = []
        while True:
            data = sock.recv(65536)
            if not data:
                break
            chunks.append(data)
    raw = b"".join(chunks).decode("utf-8", errors="replace")
    return json.loads(raw) if raw else {"status": "error", "output": "", "evalue": "empty reply"}


def report(reply: dict) -> int:
    """Print the sim's output (and the error, if any). Returns the exit code."""
    if reply.get("output"):
        print(reply["output"])
    if reply.get("status") != "ok":
        print("".join(reply.get("traceback", [])) or f"{reply.get('ename')}: {reply.get('evalue')}", file=sys.stderr)
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", nargs="?", help="Python file to execute, or '-' for stdin")
    parser.add_argument("-c", "--code", help="Python code string to execute")
    parser.add_argument("--ping", action="store_true", help="Check that a live sim is reachable")
    parser.add_argument("--host", default=os.environ.get("ISAAC_EXEC_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("ISAAC_EXEC_PORT", "8226")))
    parser.add_argument("--timeout", type=float, default=300.0, help="Seconds to wait for the reply")
    args = parser.parse_args()

    prelude = None  # code sent (and run) before the main code
    if args.ping:
        code = (
            "import omni.kit.app\n"
            "print('Isaac Sim live, kit', omni.kit.app.get_app().get_kit_version())\n"
            "import sys\n"
            "_lab = getattr(sys.modules.get('so101_scene'), 'lab', None)\n"
            "print('SO101 scene:', f'{_lab.num_envs} arms ready' if _lab is not None and _lab.ready else 'not loaded yet')"
        )
    elif args.code is not None:
        code = args.code
    elif args.file == "-":
        code = sys.stdin.read()
    elif args.file:
        path = os.path.abspath(args.file)
        # utf-8-sig also reads files that an editor saved with a byte-order mark (BOM).
        with open(path, encoding="utf-8-sig") as f:
            code = f.read()
        # The sim's scope may already have a __file__ (from an earlier program), so always overwrite it.
        prelude = f"__file__ = {path!r}"
    else:
        parser.error("give a file, '-', -c CODE, or --ping")

    try:
        if prelude is not None:
            reply = send(prelude, args.host, args.port, args.timeout)
            if reply.get("status") != "ok":
                return report(reply)
        reply = send(code, args.host, args.port, args.timeout)
    except (ConnectionRefusedError, socket.timeout, OSError) as e:
        print(
            f"Cannot reach Isaac Sim at {args.host}:{args.port} ({e}).\n"
            "Start it in Terminal 1 with .\\lab_1a\\tool\\launch_live_sim.ps1 (Step 1 of the lab guide)\n"
            "and wait until Terminal 1 prints 'SO101 scene ready'.",
            file=sys.stderr,
        )
        return 2
    return report(reply)


if __name__ == "__main__":
    sys.exit(main())
