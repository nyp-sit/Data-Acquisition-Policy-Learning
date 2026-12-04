# SO-ARM101 × Isaac Sim — Leader-Arm Teleoperation and Data Collection Guide (Windows 11)

4 Dec 2026 · Wee Chee Hong

## Overview

This guide explains how the **SO-101 leader arm** drives the simulated SO-ARM101 in Isaac Sim, and how to record demonstrations of the vial-sorting task ("Put the three vials into the vial rack") as a LeRobot dataset for training a policy. You move the real leader arm by hand; the white SO-ARM101 in the simulator copies it, picks up the vials and places them in the rack, while two simulated cameras record the scene.

The software already works on Windows 11. This guide documents it; nothing needs to be added to the project. It is a companion to the **SO-ARM101 × Isaac Sim — Windows 11 Setup Guide** (the *main guide* below), which covers installation. Finish Sections 1–4 of the main guide first, including its Windows fixes, or follow the **Installation Guide for Leader-Arm and Quest 3 Teleoperation** (`SO-ARM101_Teleop_Installation_Guide.md`), which covers the same steps.

Three ways to run the same program:

| Mode | Command (from the project folder) | Hardware |
|---|---|---|
| **Leader arm → simulator** (this guide's main workflow) | `.\run_so101.bat --leader-port COM4 --no-follower` | Leader arm |
| Leader arm → real follower **and** simulator | `.\run_so101.bat --leader-port COM4 --follower-port COM3` | Leader + follower arms |
| Keyboard only (no arm) | `.\run_so101.bat --no-start-bridge`, then press **Y** in the viewport | None |

On 8 GB GPUs, add `--single-viewport --realtime-renderer` to every command (main guide Section 1).

## Hardware and software architecture

![SO-101 leader-arm teleoperation in Isaac Sim: hardware and software architecture](media/so101_leader_teleop_architecture.svg)

*The same diagram as a PNG, for slides or documents: [media/so101_leader_teleop_architecture.png](media/so101_leader_teleop_architecture.png).*

| Hardware | Software running on it | Talks to |
|---|---|---|
| **SO-101 leader arm**: 6 Feetech STS3215 bus servos used as position sensors, gripper handle, servo driver board (USB-serial), power supply | Servo firmware only; nothing from the project | The PC over USB (COM4 in this guide) |
| **SO-101 follower arm** (optional): 6 STS3215 servos, driver board, power supply | Servo firmware only | The PC over USB (COM3); receives goal positions, reports measured positions |
| **PC: USB ports, CPU + RAM** | Process 2: `so101_leader_bridge.py` (LeRobot venv); Process 3: `dataset_writer_so101.py` (LeRobot venv); `run_so101.bat` | Bridge → Isaac Sim: UDP 127.0.0.1:5015, 60 packets/s |
| **PC: NVIDIA RTX GPU** | Process 1: Isaac Sim (Omniverse Kit, PhysX, RTX cameras) running `so101_teleop.py`; later `lerobot-train` | Receives the bridge's packets; starts the bridge and the dataset writer |
| **PC: SSD** | Calibration files (`%USERPROFILE%\.cache\huggingface\lerobot\calibration`), the dataset folder, its staging folder | Written by `lerobot-calibrate` and the dataset writer; read by the bridge and `lerobot-train` |
| **PC: monitor + keyboard** | The Isaac Sim window: viewport and key handling | The operator watches the arm and presses R / S / C |

## How the programs connect

```mermaid
flowchart LR
    OP["Operator<br/>moves the leader arm<br/>presses R / S / C in the Isaac Sim window"] -->|moves the arm| LA
    LA["SO-101 leader arm<br/>joint sensors only"] -->|"USB COM4"| BR
    subgraph P2["PROCESS 2 · LeRobot venv Python"]
        BR["so101_leader_bridge.py<br/>reads 6 joints (LeRobot SO101Leader),<br/>converts them, sends one UDP packet per tick"]
    end
    subgraph P1["PROCESS 1 · Isaac Sim Python (C:\isaacsim\python.bat)"]
        TE["so101_teleop.py<br/>UDP receiver 127.0.0.1:5015 · smoothing · watchdog 0.5 s<br/>keys R / S / C · grasp assist + success check<br/>recorder 30 FPS → staging folder"]
        EN["Isaac Sim engine (Omniverse Kit)<br/>USD scene so101_vials_sorting.usda<br/>PhysX · RTX cameras wrist + overhead (640×480)"]
        TE -->|"2 starts engine, joint targets, step()"| EN
        EN -->|"key events, camera images, joint states"| TE
    end
    subgraph P3["PROCESS 3 · LeRobot venv Python"]
        DW["dataset_writer_so101.py<br/>one run per saved episode"]
    end
    BAT["run_so101.bat<br/>the only thing you run"] -->|"1 runs python.bat so101_teleop.py + flags"| TE
    TE -.->|"3 starts it as a subprocess<br/>--leader-port COM4 --no-follower --udp-port 5015"| BR
    BR -->|"4 UDP 127.0.0.1:5015, 60 Hz"| TE
    OP -->|"keys R / S / C"| EN
    TE -->|"5 after each saved episode"| DW
    DW -->|"6"| DS[("LeRobot dataset<br/>videos + joints + task text")]
    DS --> TR["lerobot-train (ACT …)"]
```

Order of operation:

1. You run `run_so101.bat`. It runs Isaac Sim's Python (`C:\isaacsim\python.bat`) on `scripts\so101_teleop.py` with your flags.
2. `so101_teleop.py` starts the Isaac Sim engine with `SimulationApp()`: the window opens and the vials scene loads.
3. `so101_teleop.py` starts the leader bridge as a second program, with the LeRobot venv's Python named in `config\teleop_config_so101.json`.
4. The bridge reads the leader on COM4 and sends 60 UDP packets per second to 127.0.0.1:5015 on this PC. The simulated arm follows.
5. You press **S** to start and **S** to stop: the episode is saved, and the dataset writer starts as a third program.
6. The writer appends the episode to the LeRobot dataset, ready for `lerobot-train`.

## 1. Resources

| Item | Needed | Notes |
|---|---|---|
| PC | Windows 11, NVIDIA RTX GPU (12 GB or more recommended; 8 GB works with the lighter flags), about 60 GB free | Main guide Section 1 |
| Software | Isaac Sim 6.1 (6.2.0 field-tested) in `C:\isaacsim`; the project in `%USERPROFILE%\rebot-arm-dli-isaacsim`; the LeRobot venv in `%USERPROFILE%\rebot_lerobot` with the `feetech` extra | Main guide Sections 2–4 |
| Windows fixes | `run_so101.bat` (step 4.3), venv path in the config (4.4), serial-permission check skipped on Windows (4.5), `C:\tmp` (4.6), dataset writer patched for LeRobot 0.7.1 (4.7) | Check below |
| SO-101 leader arm | Assembled, with its power supply and a USB **data** cable | The leader's servos only report positions; you move the arm |
| SO-101 follower arm | Optional (Section 8) | Its own power supply and USB cable |
| USB-serial driver | Usually installed by Windows | If no COM port appears: WCH CH340/CH343 driver for the servo driver board |
| Space | A desk where you can move the leader and see the monitor | Clamp the leader's base to the desk so it does not tip |

Check the installation from PowerShell:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
Test-Path run_so101.bat, C:\isaacsim\python.bat, ..\rebot_lerobot\.venv\Scripts\python.exe, C:\tmp
Select-String -Path config\teleop_config_so101.json -Pattern '"python"'
(Select-String -Path scripts\so101_leader_bridge.py -Pattern 'os.name != "nt"').Count
(Select-String -Path scripts\dataset_writer_so101.py -Pattern "RGBEncoderConfig|LeRobotDataset\.resume\(").Count
& ..\rebot_lerobot\.venv\Scripts\python.exe -c "import lerobot, rustypot; print('LeRobot', lerobot.__version__, 'rustypot OK')"
```

Expected: four `True`, `"python": "../rebot_lerobot/.venv/Scripts/python.exe"`, `2`, `4`, and `LeRobot 0.7.1 rustypot OK` (or your version). Anything else: redo the matching step of the main guide (4.3–4.7 or 4.2).

## 2. Files involved

No files are added. These are the project files the leader workflow uses:

| File | Runs in | Role |
|---|---|---|
| `run_so101.bat` | PowerShell | Launcher: runs `C:\isaacsim\python.bat scripts\so101_teleop.py` with your flags (main guide step 4.3) |
| `scripts\so101_teleop.py` | Isaac Sim Python | The teleop program: starts Isaac Sim, loads the scene, starts the bridge, receives packets, moves the arm, handles keys, grasp assist, success check, recording |
| `scripts\so101_leader_bridge.py` | LeRobot venv | Reads the leader (and drives the optional follower) through LeRobot, sends UDP packets; `--mock` plays a scripted motion |
| `scripts\so101_protocol.py` | Both | Packet format and the mapping from leader values to simulator joint angles |
| `scripts\episode_recorder.py` | Isaac Sim Python | Stages each episode's frames (JPEG + joints) and queues the dataset writer |
| `scripts\dataset_writer_so101.py` | LeRobot venv | Converts one staged episode into the LeRobot dataset (H.264 videos) |
| `scripts\build_scene_so101.py` | Isaac Sim Python | Rebuilds `scenes\so101_vials_sorting.usda` if it is missing or outdated |
| `scripts\domain_randomization.py` | Isaac Sim Python | Places the vials (and lighting, camera jitter) at random on every reset |
| `scripts\replay_episode_so101.py` | LeRobot venv | Sends a recorded episode's actions back to Isaac Sim |
| `config\teleop_config_so101.json` | — | UDP address and rate, watchdog, LeRobot Python path, calibration IDs, follower options, smoothing |
| `config\grasp_config_so101.json` | — | Physics step (1/120 s), robot and vial paths, rack position and success thresholds |
| `config\domain_randomization_so101.json` | — | Vial spawn ranges, lighting, cameras, and the `recording` settings (30 FPS, 640×480, dataset folder, repo ID, task text) |

## 3. Connect and calibrate the arms

Calibration tells LeRobot each joint's middle position and range, so the six readings mean the same thing on every arm. Do it once per arm (and again if a servo is replaced or the arm is reassembled).

### 3.1 Find the COM ports

Power the leader, plug its USB cable into the PC, then:

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
lerobot-find-port
```

Unplug the USB cable when it asks and press Enter: it names the port that disappeared, for example `COM4`. Plug it back in. Do the same for the follower if you have one. You can also look in **Device Manager → Ports (COM & LPT)**. This guide uses **COM4 = leader** and **COM3 = follower**; use your own numbers everywhere below.

### 3.2 Calibrate the leader

```powershell
lerobot-calibrate `
  --teleop.type=so101_leader `
  --teleop.port=COM4 `
  --teleop.id=so101_leader
```

1. Move every joint to the middle of its range (the arm roughly in an upright "L"), then press Enter.
2. Move each joint slowly through its full range, including the gripper handle, then press Enter to save.

The ID must be **`so101_leader`**: the bridge loads the calibration with the `"id"` in the `"leader"` section of `config\teleop_config_so101.json`. The file is saved under `%USERPROFILE%\.cache\huggingface\lerobot\calibration`.

### 3.3 Calibrate the follower (only for Section 8)

```powershell
lerobot-calibrate `
  --robot.type=so101_follower `
  --robot.port=COM3 `
  --robot.id=so101_follower
```

Same procedure. The ID must match `"id": "so101_follower"` in the `"follower"` section of the config.

## 4. Test without the arm

These use the bridge's scripted motion (`--mock`), so no arm or COM port is needed. Run them once after installation and after any change to the setup.

### 4.1 Headless regression test (about 1–2 minutes)

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101.bat --headless --realtime-renderer --test
```

The bridge plays a fixed grasp-like motion; Isaac Sim follows 330 packets, then checks the result. It worked when the log ends with five PASS lines:

```text
[so101-leader] MOCK sender enabled; real hardware is not being accessed
[so101-leader] Sending to udp://127.0.0.1:5015 at 60.0 Hz (sim_source=follower)
...
[test] packets=330 tracking_error_deg=0.323 base=[-0.021, 0.45, -0.03] joints_deg=[-0.0, -4.63, 33.07, 0.04, -0.0, 1.0]
[test-PASS] packets
[test-PASS] joints_finite
[test-PASS] arm_tracking
[test-PASS] base_anchored
[test-PASS] vials_settled
```

(Output from the field-test laptop, 4 Dec 2026; your `tracking_error_deg` may differ slightly.)

`tracking_error_deg` is the largest difference between the commanded and the simulated joints (limit 4°); `base_anchored` checks the robot did not move off its mount; `vials_settled` checks the vials rest on the table.

### 4.2 Recording smoke test (window open, about 3 minutes)

```powershell
cd $HOME\rebot-arm-dli-isaacsim
Remove-Item -Recurse -Force datasets\so101_vials_smoke_test, datasets\.so101_vials_smoke_test_staging -ErrorAction SilentlyContinue
.\run_so101.bat --single-viewport --realtime-renderer --auto-record 2 `
  --dataset-root datasets\so101_vials_smoke_test `
  --repo-id local/so101_vials_smoke_test
```

Leave the window alone until it closes itself. It worked when the log shows `[dataset-writer] episode=0, frames=...`, then `episode=1`, and `[dataset] Episode saved; total completed: 2`, with no `[dataset-error]`. `success=False` and `in_rack=0/3` are expected: the scripted motion never places the vials. Then check the camera frames with the main guide's `check_frames.py` (step 8.1):

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
cd $HOME\rebot_lerobot
python check_frames.py "$HOME\rebot-arm-dli-isaacsim\datasets\so101_vials_smoke_test" 0
```

`front` and `external` must change well above 2 between checkpoints. Delete the smoke-test folder afterwards.

## 5. First session with the leader arm

### 5.1 Start

1. Power the leader and plug it in. Place it in a relaxed pose, roughly matching the simulated arm's start pose (upright).
2. Close any other program that uses the port (another LeRobot run, a serial monitor, the Arduino IDE).
3. Start without recording, to get used to the controls:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101.bat --leader-port COM4 --no-follower --single-viewport --realtime-renderer --no-recording
```

The first launch takes a few minutes (shader cache). Then you should see, in this order:

```text
[ik] Forward kinematics vs physics: gripper error 0.1 mm (OK)
[RESET] seed=601 objects: vial_1=(-0.070,0.120), vial_2=(-0.150,0.280), vial_3=(-0.115,0.195)
============================================================================
  SO-101 Leader -> Isaac Sim SO-ARM101 (white) teleoperation
  Receiver: udp://127.0.0.1:5015
  Linkage: simulation only
...
[so101-leader] Connected to COM4; calibration ID=so101_leader
[so101-follower] No follower port given or found; running sim-only teleoperation from the leader
[so101-leader] Sending to udp://127.0.0.1:5015 at 60.0 Hz (sim_source=follower)
[so101-leader] seq=0 q_sim_deg=[...] sim-only
[teleop:LIVE] packets=... q_deg=[...] jaw_cmd=...deg jaw_actual=...deg src=LEADER attached=none nearest=vial_1 d=0.225m in_rack=0/3
```

`sim_source=follower` is the config default; with `--no-follower` there is no follower data, so the simulator mirrors the leader (`src=LEADER`).

### 5.2 Move the arm

- The simulated arm copies the leader joint by joint, about 60 times per second. Move slowly at first.
- Squeeze the leader's gripper handle: the simulated jaw closes. Release: it opens.
- Click once inside the 3D viewport so it has keyboard focus, then press **R** to reset and randomise the vials.
- Use the mouse to change the view (main guide Appendix A): Alt + left-drag to orbit, middle-drag to pan, scroll to zoom. Avoid right-mouse + W/A/S/D: **S** starts a recording.

### 5.3 Read the status line

Once per second Isaac Sim prints one status line:

| Field | Meaning |
|---|---|
| `[teleop:LIVE]` | Packets are arriving. `HOLD` = no packet for 0.5 s: the arm holds its last target. `KB` = keyboard mode. ` REC` is added while recording |
| `packets=` | Packets received so far (should grow by about 60 per second) |
| `q_deg=[...]` | Commanded joints in degrees: Rotation, Pitch, Elbow, Wrist_Pitch, Wrist_Roll, Jaw |
| `jaw_cmd` / `jaw_actual` | Commanded and simulated jaw angle (70° ≈ open, 0° ≈ closed) |
| `src=` | `LEADER` or `FOLLOWER`: whose measurements the simulator mirrors |
| `attached=` | The vial held by the grasp assist, or `none` |
| `nearest=` / `d=` | Nearest vial and its distance from the gripper (m) |
| `in_rack=` | Vials in the rack, out of 3 |

The bridge also prints one line per second, `[so101-leader] seq=... q_sim_deg=[...]`, with the joint angles it sends.

### 5.4 Pick up a vial

1. Open the gripper and bring it down around a vial. In the main viewport a thin guide line runs from the gripper to the nearest vial: **green** when the vial is inside the gripper's grasp zone, **orange** otherwise (the line is hidden while recording and never appears in the recorded cameras).
2. Squeeze the handle. When the jaw closes with a vial in the zone, the **grasp assist** attaches it: `[GRASP] vial_1 attached at gripper distance 0.0xxm`. The vial now moves with the gripper (pure contact physics alone lets small vials slip out of the fingers).
3. Move it over the rack and lower it into a hole. Open the gripper: `[RELEASE] vial_1 released; gravity takes over`, then `[SORT] In the vial rack: vial_1 (1/3)`.
4. With all three vials in the rack, still and the gripper open for 0.35 s: `[SUCCESS] All vials are stable in the rack`.

## 6. Controls

The leader arm moves the robot; the keyboard controls the session. Keys act only while the Isaac Sim viewport has focus (click it once).

| Key | Leader mode (default) | Keyboard mode (toggle with **Y**) |
|---|---|---|
| **S** | Start recording / stop and save the episode | Move the gripper backward |
| **C** | Cancel (discard) the current episode | Tilt the gripper down |
| **R** | Reset the scene and randomise the vials (saves first if recording) | Same |
| **Y** | Switch to keyboard mode | Switch back to leader mode |
| **W / A / D**, arrows | No effect | Move the gripper forward, left, right, up, down |
| **Q / E** | No effect | Roll the wrist |
| **Z** | No effect | Tilt the gripper up |
| **G** | No effect | Open or close the jaw |
| **B** | No effect | Step size 5 / 15 mm |
| **T** | No effect | Start or stop recording |

In keyboard mode the bridge keeps running (so recording stays allowed), but the leader's targets are ignored. Press Y again to give control back to the leader; the arm then jumps to the leader's pose, so move the leader near the simulated pose first.

## 7. Record a dataset

### 7.1 Start a recording session

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101.bat --leader-port COM4 --no-follower --single-viewport --realtime-renderer `
  --dataset-root datasets\so101_vials_lesson1 `
  --repo-id local/so101_vials_lesson1 `
  --task-name "Put the three vials into the vial rack"
```

- **Window open.** Never add `--headless` when recording: on Windows with Isaac Sim 6.2 it saves the same camera picture in every frame (main guide Section 6).
- **Folder rules** (main guide step 6.1): relative paths count from the project folder; the same folder again adds episodes to the existing dataset; do not create the folder yourself; leave `.<name>_staging` alone.
- Without `--dataset-root` / `--repo-id` / `--task-name`, the values in the `"recording"` section of `config\domain_randomization_so101.json` apply (`datasets\so101_vials_front_side`, `local/so101_vials_front_side`).

### 7.2 Each episode

1. **R**: reset and randomise. Wait for the vials to settle.
2. Bring the leader to a calm start pose above the table, gripper open.
3. **S**: start recording. The terminal prints `[record] Episode started at 30 FPS -> ...` and the status line shows `REC`.
4. Do the task: one vial at a time, grasp, lift, place in the rack, release. Move smoothly; avoid long pauses.
5. After `[SUCCESS]`, return the arm to a calm pose and press **S** to stop and save. Example output (your frame counts and episode numbers will differ):

```text
[record] Episode queued: 612 frames, success=True
[dataset] Processing episode_20261204_... in the background
[dataset-writer] episode=3, frames=612, root=...\datasets\so101_vials_lesson1
[dataset] Episode saved; total completed: 4
```

6. A failed or messy attempt: press **C** to discard it (`[record] Current episode canceled; no dataset data was written`), then **R**.

You can keep working while an episode converts in the background. When you close the window, Isaac Sim waits for pending episodes (`[dataset] Waiting for background episode writes to finish...`); do not kill it during that time.

Aim for 50 or more consistent, successful episodes for ACT. Keep the same task text for the whole dataset.

### 7.3 What each episode contains

| Feature | Content |
|---|---|
| `observation.state` | 6 simulated joint positions (shoulder_pan … gripper), converted to SO-101 leader units |
| `action` | The 6 leader values exactly as the bridge read them (what a policy will learn to output) |
| `observation.images.front` | Wrist camera (`/World/Robot/gripper/WristCameraMount/FrontCamera`), 480×640, H.264 video |
| `observation.images.external` | Overhead camera (`/World/Cameras/External`), 480×640, H.264 video |
| `task` | The `--task-name` text |
| Rate, robot type | 30 FPS of simulated time, `so101_follower` |
| `episode_metadata\episode_NNNNNN.json` | Extra record per episode: success, grasp, maximum vial lift, randomisation seed and vial positions, image-quality numbers |

### 7.4 Check, view, replay

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
cd $HOME\rebot_lerobot
python check_frames.py "$HOME\rebot-arm-dli-isaacsim\datasets\so101_vials_lesson1" 0

lerobot-dataset-viz `
  --repo-id local/so101_vials_lesson1 `
  --root "$HOME\rebot-arm-dli-isaacsim\datasets\so101_vials_lesson1" `
  --mode local --episode-index 0
```

To replay an episode in Isaac Sim (main guide Section 7), start a receiver in terminal 1:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101.bat --no-start-bridge --no-recording --no-dr --single-viewport --realtime-renderer
```

and send the recorded actions from terminal 2:

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
cd $HOME\rebot-arm-dli-isaacsim
$env:PYTHONPATH = "scripts"
python scripts\replay_episode_so101.py `
  --dataset-root datasets\so101_vials_lesson1 --repo-id local/so101_vials_lesson1 --episode 0
Remove-Item Env:PYTHONPATH
```

`--loop` repeats the episode. The replay drives the arm only; with `--no-dr` the vials start at their default positions, not the recorded ones.

### 7.5 Train and run the policy

Train exactly as in main guide Section 9 / step 9.1, with your dataset:

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
lerobot-train `
  --policy.type=act `
  --policy.device=cuda `
  --policy.use_amp=true `
  --policy.push_to_hub=false `
  --dataset.repo_id=local/so101_vials_lesson1 `
  "--dataset.root=$HOME\rebot-arm-dli-isaacsim\datasets\so101_vials_lesson1" `
  "--output_dir=$HOME\rebot_lerobot\outputs\train\act_so101_lesson1" `
  --steps=20000 --batch_size=8 --num_workers=4
```

Close Isaac Sim first on an 8 GB GPU. Then run the trained policy in Isaac Sim with main guide Section 11.

## 8. Real follower arm linked to the simulator (optional)

With a follower connected, the bridge sends every leader reading to the real follower and reads the follower's measured joints back. The simulator then mirrors the **real follower**, not the leader (`src=FOLLOWER`), so the simulated arm shows what the real arm actually did.

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101.bat --leader-port COM4 --follower-port COM3 --single-viewport --realtime-renderer
```

Expected extra lines: `[so101-follower] Real arm linked on COM3; the simulation will mirror its measured joints`, and the bridge's per-second line ends with `follower=[...]` instead of `sim-only`.

Safety:

- Start both arms in similar poses: the follower moves to the leader's pose at once, and the bridge sets no step limit.
- Clear the follower's workspace, and keep a hand near its power switch.
- On closing, the bridge disconnects the follower (`[so101-follower] Real arm disconnected`).

The recorded dataset still uses the **simulator's cameras**, so it belongs with simulator data (main guide Section 12.2, B2). To mirror the leader even when a follower is linked, set `"sim_source": "leader"` in the `"follower"` section of `config\teleop_config_so101.json`.

## 9. Tuning

### 9.1 Launch flags (`run_so101.bat`)

| Flag | Use |
|---|---|
| `--leader-port COM4` | Leader port. Always give it on Windows: automatic detection only scans Linux device names |
| `--follower-port COM3` | Link the real follower (Section 8) |
| `--no-follower` | Simulator only. Use it whenever no follower is connected: the config enables the follower by default, and without this flag the start-up banner wrongly says `Linkage: real follower + simulation (linked)` |
| `--single-viewport` | Only the main viewport; the recorded cameras still render in the background |
| `--realtime-renderer` | Real-Time renderer instead of Path Tracing (lighter; needed on 8 GB GPUs) |
| `--dataset-root`, `--repo-id`, `--task-name` | Where and how episodes are saved (Section 7.1) |
| `--no-recording` | Disable S / C recording |
| `--no-dr` | Fixed scene: R resets the vials without randomising |
| `--seed N` | Randomisation seed (default from the config, 601) |
| `--no-start-bridge` | Start only Isaac Sim; run the bridge yourself (9.3) |
| `--leader-python PATH` | LeRobot venv Python, instead of the config's path |
| `--scene`, `--grasp-config`, `--dr-config`, `--config` | Other scene and config files, for example the green-cube task (`run_so101_cube.bat`) |
| `--rebuild-scene` | Rebuild `scenes\so101_vials_sorting.usda` |
| `--headless` | No window. Tests only; never when recording |
| `--test`, `--test-recording`, `--test-packets N` | Mock regression test (Section 4.1) |
| `--auto-record N` | Record N episodes of the scripted motion, then exit (Section 4.2) |

### 9.2 `config\teleop_config_so101.json`

| Setting | Default | Meaning |
|---|---|---|
| `udp.host`, `udp.port` | 127.0.0.1, 5015 | Where the bridge sends and Isaac Sim listens |
| `udp.send_hz` | 60 | Packets per second |
| `udp.watchdog_timeout_s` | 0.5 | After this long without packets the arm holds its pose (`HOLD`) |
| `leader.id`, `follower.id` | so101_leader, so101_follower | Calibration IDs (Section 3) |
| `leader.python` | ../rebot_lerobot/.venv/Scripts/python.exe | Python used for the bridge and the dataset writer (main guide step 4.4) |
| `follower.enabled` | true | Try to link a follower unless `--no-follower` |
| `follower.sim_source` | follower | Mirror the follower's measured joints when present (`leader` = always the leader) |
| `command_filter.mode` | drive | `drive`: joints move through their motors; `direct`: arm joints are set to the target each step |
| `command_filter.alpha` / `fast_alpha` / `fast_threshold_deg` | 0.5 / 0.9 / 1.0 | Smoothing: moves 50 % of the way to the target per step, 90 % when more than 1° away |
| `command_filter.deadband_deg` | 0.05 | Ignore smaller changes (sensor noise at rest) |
| `command_filter.max_arm_step_deg` | 20 | Largest arm change per step |
| `command_filter.jaw_alpha`, `max_jaw_step_deg` | 0.6, 25 | The same for the jaw |

Save JSON edits as UTF-8 without a byte-order mark (main guide step 4.4).

### 9.3 Run the bridge yourself

Useful to see the bridge's own messages or to use bridge options:

```powershell
# terminal 1
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101.bat --no-start-bridge --single-viewport --realtime-renderer
# terminal 2
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
cd $HOME\rebot-arm-dli-isaacsim
python scripts\so101_leader_bridge.py --leader-port COM4 --no-follower
```

Bridge options: `--follower-port`, `--no-follower`, `--sim-source follower|leader`, `--rate HZ`, `--host`, `--udp-port`, and `--mock --mock-profile grasp` (scripted motion, no hardware). Stop with Ctrl+C: `[so101-leader] Stopped and closed the serial port`.

## 10. How it works

### 10.1 The bridge (`so101_leader_bridge.py`)

1. Loads `config\teleop_config_so101.json` and opens the leader through LeRobot's SO-101 leader class (`SO101Leader`, or `SOLeader` in this LeRobot version), with the calibration ID from the config. It refuses to start if the arm is not calibrated.
2. Optionally opens the follower the same way.
3. Every 1/60 s: reads the six leader values (`leader.get_action()`); if a follower is linked, sends them to it (`follower.send_action(...)`) and reads its measured positions; builds one packet and sends it by UDP.

Each packet is a small JSON message (`so101_protocol.py`):

| Field | Content |
|---|---|
| `sequence`, `timestamp` | Counter and send time; Isaac Sim drops out-of-order packets |
| `joint_positions` | 6 simulator joint targets in radians: Rotation, Pitch, Elbow, Wrist_Pitch, Wrist_Roll, Jaw |
| `leader_positions` | The 6 raw leader values, kept for the dataset's `action` |
| `follower_positions` | The follower's measured joints in radians (only when linked) |
| `gripper_position` | Jaw openness 0…1, for status lines |

The conversion from leader values to simulator angles is NVIDIA's SO-101 workshop mapping: each arm value from −100 to 100 (gripper 0 to 100) is spread over the simulated joint's range:

| Leader joint | Simulator joint | Range (degrees) |
|---|---|---|
| shoulder_pan | Rotation | −110 … 110 |
| shoulder_lift | Pitch | −100 … 100 |
| elbow_flex | Elbow | −100 … 90 |
| wrist_flex | Wrist_Pitch | −95 … 95 |
| wrist_roll | Wrist_Roll | −160 … 160 |
| gripper | Jaw | −10 … 100 |

### 10.2 The teleop program (`so101_teleop.py`)

At start-up it reads the flags, starts Isaac Sim (`SimulationApp`), limits the window loop to 30 updates per second with a lighter renderer, opens or rebuilds the scene, creates the physics world (step 1/120 s), the robot, the three vials and the cameras, builds the domain randomiser and the recorder, checks its kinematics against PhysX (`[ik] ... OK`, used by keyboard mode), opens the UDP receiver, resets the scene, and starts the bridge.

Then, every loop:

1. **Receive:** read all waiting packets and keep the newest. With none for 0.5 s, print `[watchdog] Leader data timed out` and hold the last target.
2. **Smooth:** clamp the targets to the joint limits, then move the commanded joints toward them with the `command_filter` settings (9.2), so sensor noise does not shake the arm and fast moves stay stable.
3. **Keys:** R / S / C / Y and the keyboard-mode keys (Section 6).
4. **Drive:** send the commanded joints to the simulated motors.
5. **Grasp assist:** when the gripper value drops below 30 (of 100) with a vial inside a 4.5 cm zone in front of the fingers, attach the vial to the gripper; release it when the value rises above 60.
6. **Step** the physics (and render), then update the task state: vials in the rack (within 5.5 cm of the rack centre, at the right height), and success once all three are in, still, and released for 0.35 s.
7. **Record:** while recording, capture a frame every 1/30 s of simulated time: both camera images, the `action` (raw leader values) and the `observation.state` (simulated joints converted back to leader units).
8. Print the status line once per second.

### 10.3 Recording and conversion

The recorder writes each episode to `.<dataset name>_staging` next to the dataset (JPEG images, joints, metadata). When you stop an episode, it queues the episode and starts `dataset_writer_so101.py` with the LeRobot venv Python, one episode at a time in the background. The writer creates the dataset on the first episode (or resumes it), adds the frames, encodes the two videos as H.264, writes `episode_metadata\episode_NNNNNN.json`, and deletes the staged copy.

### 10.4 Known caveat: joint units

LeRobot 0.7.1 reports the SO-101 leader's arm joints **in degrees** by default (`use_degrees = True` in its SO-101 leader configuration; the gripper stays 0–100). The workshop mapping in 10.1 was written for the older −100…100 units. The two still work together, but not one-to-one: a leader angle in degrees is read as if it were a −100…100 value, so the simulated arm turns about 1.1× as far at the base, about 0.95× at the elbow and wrist flex, and 1.6× at the wrist roll, compared with the real leader. In practice you steer by watching the simulator, so the task is still easy to do.

What this means for your data:

- `action` holds the leader's degrees; `observation.state` holds the simulated joints in −100…100 units. ACT normalises each feature on its own, so training and running the policy **in the simulator** are consistent: the policy outputs leader-style values, and they go through the same mapping.
- Before **mixing** these episodes with real-arm recordings, check the wrist-roll test and the joint ranges in main guide step 13.6.

## 11. Troubleshooting

| Symptom | Fix |
|---|---|
| `LeRobot Python was not found: ...\.venv\bin\python` | Main guide step 4.4, or add `--leader-python $HOME\rebot_lerobot\.venv\Scripts\python.exe` |
| `No /dev/ttyUSB* or /dev/ttyACM* device was detected` | Add `--leader-port COM4` |
| `The current user cannot read or write the serial port: COMx` | Main guide step 4.5 |
| `could not open port 'COM4'` / `Access is denied` | Another program holds the port (a previous run, `lerobot-calibrate`, a serial monitor). Close it, or unplug and replug |
| `The leader is not calibrated` | Run Section 3.2 with `--teleop.id=so101_leader` |
| `The follower is not calibrated` | Run Section 3.3. The error message suggests `--teleop.id`; for the follower the flag is `--robot.id=so101_follower` |
| No COM port in Device Manager | Data cable, another USB port, leader powered; install the WCH CH340/CH343 driver |
| `ImportError: 'rustypot' is required` | From `rebot_lerobot`, venv active: `uv pip install -e ".\lerobot[dataset,viz,training,feetech,hardware]"` |
| `[watchdog] Leader data timed out` on every line, `packets=` barely rising | Path Tracing is too heavy: add `--realtime-renderer` (and `--single-viewport`) |
| `[watchdog] Leader data timed out` after working normally | USB cable or power of the leader; if the bridge crashed, the terminal shows `[so101-leader-error]` and Isaac Sim stops with `Leader bridge exited` |
| Banner says `Linkage: real follower + simulation (linked)` with no follower | Add `--no-follower` |
| The simulated arm turns further than the leader (most at the wrist roll) | Expected with LeRobot's degree units (10.4) |
| A joint moves the wrong way or sits far from the leader's pose | Recalibrate that arm (Section 3); check the ID matches the config |
| S does nothing | Click the viewport first. In keyboard mode (`KB`), S moves the arm and T records |
| `[record-warn] The leader is offline; refusing to start an empty episode` | Packets are not arriving: check the status line shows `LIVE` |
| `[physics] Non-finite joint values detected` | The arm was driven into the geometry: press R, or restart |
| `TypeError: ... unexpected keyword argument 'vcodec'` | Main guide step 4.7; delete the dataset and its `_staging` folder, record again |
| `Dataset directory exists but is not a valid LeRobot dataset` | Do not create the dataset folder yourself; choose a new `--dataset-root` |
| `[dataset-error] Failed to convert ...` | Read the writer's message above it; staged files are kept. Usually missing extras (`uv pip install -e ".\lerobot[dataset,...]"`) |
| Camera images frozen in the dataset; `check_frames.py` below 2 | Recorded with `--headless`. Delete and record with the window open |
| Isaac Sim freezes or crashes on launch | Driver 595.97, `C:\isaacsim\clear_caches.bat`, the lighter flags |

## Notes and sources

**About this guide.** It documents the project as it is on 4 Dec 2026, including the Windows changes from the main guide, without adding or changing code. The behaviour described in Sections 5–10 comes from reading `so101_teleop.py`, `so101_leader_bridge.py`, `so101_protocol.py`, `episode_recorder.py`, `dataset_writer_so101.py` and the three config files. The joint-unit caveat (10.4) comes from LeRobot 0.7.1's installed source (`teleoperators\so_leader\config_so_leader.py`).

**Checked on 4 Dec 2026** on the field-test laptop of the main guide (Windows 11 Home, RTX 5060 Laptop GPU 8 GB, Isaac Sim 6.2.0, LeRobot 0.7.1): the Section 4.1 test passed (output above), and the Section 4.2 smoke test passed in the main guide's field test. The physical leader workflow (Sections 3, 5–8) is reported working by the lab; the example log lines in Sections 5 and 7 follow the program's messages, with the numbers shown as `...` where they depend on your session.

**Sources**

- [Seeed Studio: SO-ARM101 with Isaac Sim (Linux guide)](https://wiki.seeedstudio.com/soarm101_isaac_sim_dli/)
- [Seeed-Projects/rebot-arm-dli-isaacsim](https://github.com/Seeed-Projects/rebot-arm-dli-isaacsim)
- [Seeed-Projects/lerobot](https://github.com/Seeed-Projects/lerobot)
- [LeRobot SO-101 documentation (assembly, ports, calibration)](https://huggingface.co/docs/lerobot/so101)
- [Isaac Sim 6.1 requirements](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/installation/requirements.html)
- Companion guides: *SO-ARM101 × Isaac Sim — Windows 11 Setup Guide* (installation, training, policy runs) and *SO-ARM101 × Isaac Sim — Meta Quest 3 VR Teleoperation Guide* (the same workflow with a VR headset instead of the leader arm)
