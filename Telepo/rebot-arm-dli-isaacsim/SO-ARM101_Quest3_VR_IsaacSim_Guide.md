# SO-ARM101 × Isaac Sim — Meta Quest 3 VR Teleoperation Guide (Windows 11)

4 Dec 2026 · Wee Chee Hong

## Overview

This guide replaces the SO-101 **leader arm** with a **Meta Quest 3** headset and its controllers. You move the simulated SO-101 in Isaac Sim with your hand, close the gripper with the trigger, and record demonstrations into the same LeRobot dataset format as the leader-arm workflow. The scene (vials and rack), cameras, grasp assist, success check, recorder and dataset writer are all reused unchanged.

It is a companion to the **SO-ARM101 × Isaac Sim — Windows 11 Setup Guide** (called the *main guide* below). Install first: either Sections 1–4 of the main guide plus `websockets`, or the **Installation Guide for Leader-Arm and Quest 3 Teleoperation** (`SO-ARM101_Teleop_Installation_Guide.md`), which covers everything this guide needs.

| | Leader-arm workflow (main guide) | Quest 3 workflow (this guide) |
|---|---|---|
| Input device | SO-101 leader arm on USB (COM4) | Quest 3 Touch Plus controller |
| Program that reads it | `so101_leader_bridge.py` (LeRobot venv) | Quest Browser runs `so101_vr.html` (WebXR) and sends controller poses to `so101_vr_bridge.py` (LeRobot venv) |
| What the bridge sends Isaac Sim | 6 joint angles, UDP 127.0.0.1:5015 | Hand motion since the grip was squeezed, plus trigger and buttons, UDP 127.0.0.1:5017 |
| Where joint angles come from | Leader arm encoders | Inverse kinematics (IK) inside Isaac Sim, on the robot's USD model |
| Isaac Sim program | `so101_teleop.py` | `so101_vr_sim.py` (adds VR input to `so101_teleop.py`) |
| You run | `run_so101.bat` | `run_so101_vr.bat` |
| Start / stop recording | **S** key in the Isaac Sim window | **A** button on the controller (S still works) |
| Dataset | `observation.state`, `action` (6 joints), `front` + `external` cameras, 30 FPS | Identical format, so the same training and policy steps apply |

**Why WebXR in the Quest Browser.** The Quest Browser already supports WebXR, so nothing is installed on the headset and no SteamVR or Quest Link is needed. A web page in the headset reads the controllers 72–120 times per second and streams them to the PC over a WebSocket. NVIDIA's own XR teleoperation stack (Isaac Teleop with CloudXR) runs on Linux only, as noted in Appendix C.4 of the main guide.

**Two ways to connect the headset to the PC:**

| | USB cable (recommended in labs) | Wi-Fi |
|---|---|---|
| Needs | Developer mode on the Quest, a USB-C data cable, `adb` | Headset and PC on the same network, a firewall rule |
| Page address in the headset | `http://localhost:8443` (through `adb reverse`) | `https://<PC IP>:8443` (self-signed certificate) |
| Pros | No certificate warning; works on school/office Wi-Fi that blocks device-to-device traffic; lowest latency | No cable, no developer account |
| Cons | Cable; one-time developer setup | Certificate warning once per headset; blocked on networks with client isolation |

## Hardware and software architecture

![SO-101 VR teleoperation in Isaac Sim: hardware and software architecture](media/so101_quest3_vr_architecture.svg)

*The same diagram as a PNG, for slides or documents: [media/so101_quest3_vr_architecture.png](media/so101_quest3_vr_architecture.png).*

Everything except the web page runs on the PC. The headset only runs the browser page, and the only link between the headset and the PC is one WebSocket on port 8443, over a USB-C cable or Wi-Fi.

| Hardware | Software running on it | Talks to |
|---|---|---|
| **Meta Quest 3 headset** (Snapdragon XR2 Gen 2, colour passthrough, inside-out tracking, Wi-Fi 6E, USB-C) | Meta Horizon OS → Quest Browser → `so101_vr.html` (WebXR) | The bridge on the PC: WebSocket port 8443, sending poses and buttons, receiving status and haptics |
| **Touch Plus controllers** (right: grip, trigger, A, B, thumbstick; left: X) | None of the project's code; the headset tracks them and the page reads them | The headset (wireless, tracked by its cameras) |
| **USB-C data cable** *or* **Wi-Fi router** | `adb reverse tcp:8443` (USB) or HTTPS with a self-signed certificate (Wi-Fi) | Carries the WebSocket between the headset and the PC |
| **PC: CPU + RAM** | Process 2: `so101_vr_bridge.py` (LeRobot venv); Process 3: `dataset_writer_so101.py` (LeRobot venv); `run_so101_vr.bat` | Bridge → Isaac Sim: UDP 127.0.0.1:5017; Isaac Sim → bridge: status replies |
| **PC: NVIDIA RTX GPU** | Process 1: Isaac Sim (Omniverse Kit, PhysX, RTX cameras) with `so101_vr_sim.py` + `so101_teleop.py`; later `lerobot-train` | Receives VR commands; starts the bridge and the dataset writer |
| **PC: SSD** | LeRobot dataset folder (`datasets\so101_vials_vr`), staging folder, checkpoints | Written by the dataset writer, read by `lerobot-train` |
| **PC: monitor** | The Isaac Sim window (viewport) | The operator sees it through the headset's passthrough |

## How the programs connect

```mermaid
flowchart LR
    OP["Operator<br/>wears Quest 3 (passthrough)<br/>holds the right controller"] --> QB
    subgraph HS["Quest 3 headset"]
        QB["Quest Browser<br/>so101_vr.html (WebXR page)<br/>controller poses + buttons"]
    end
    subgraph P2["PROCESS 2 · LeRobot venv Python"]
        BR["so101_vr_bridge.py<br/>serves the page + WebSocket :8443<br/>clutch, scaling, buttons → events"]
    end
    subgraph P1["PROCESS 1 · Isaac Sim Python (C:\isaacsim\python.bat)"]
        VS["so101_vr_sim.py<br/>gripper-tip target → IK → joint targets<br/>A / B / X buttons → record / reset / cancel"]
        TE["so101_teleop.py (unchanged)<br/>scene, PhysX, cameras, grasp assist,<br/>success check, recorder 30 FPS"]
        VS --> TE
    end
    subgraph P3["PROCESS 3 · LeRobot venv Python"]
        DW["dataset_writer_so101.py<br/>one run per saved episode"]
    end
    BAT["run_so101_vr.bat<br/>the only thing you run"] -->|"1"| VS
    VS -->|"2 starts as a subprocess"| BR
    QB <-->|"3 WebSocket: USB (adb reverse) or Wi-Fi (HTTPS)"| BR
    BR -->|"4 UDP 127.0.0.1:5017, 60 Hz"| VS
    VS -.->|"status: recording, vials in rack"| BR
    TE -->|"5 after each episode"| DW
    DW -->|"6"| DS[("LeRobot dataset<br/>datasets\so101_vials_vr")]
    DS --> TR["lerobot-train (ACT …)"]
```

Order of operation:

1. You run `run_so101_vr.bat`: it runs Isaac Sim's Python on `scripts\so101_vr_sim.py`, which starts Isaac Sim and loads the vials scene exactly like `run_so101.bat`.
2. `so101_vr_sim.py` starts `so101_vr_bridge.py` with the LeRobot venv Python (the same Python the leader bridge uses, from `config\teleop_config_so101.json`). The bridge prints the address to open in the headset.
3. In the headset, the Quest Browser opens the page and connects back to the bridge with a WebSocket. **Enter VR** starts a passthrough session: you see your room (and your PC monitor) with the controllers tracked.
4. Every frame the page sends controller poses and buttons; the bridge turns them into one command packet 60 times a second and sends it to Isaac Sim on UDP port 5017.
5. Isaac Sim moves the arm, and while you record (A button) it captures 30 frames per second. After each saved episode the dataset writer converts it, as in the main guide.
6. The writer appends the episode to the LeRobot dataset, ready for `lerobot-train`.

## 1. Resources

| Item | Needed | Notes |
|---|---|---|
| PC | Windows 11, NVIDIA RTX GPU, the main guide's Sections 1–4 done (including step 4.7) | 8 GB GPUs: add `--single-viewport --realtime-renderer` to every launch, as in the main guide |
| Meta Quest 3 (or 3S) | Updated, paired with the Meta Horizon phone app, both Touch Plus controllers charged | Quest 2 and Quest Pro also run the page (Quest 2 passthrough is black and white) |
| USB-C **data** cable | USB mode | A charge-only cable is not detected by `adb` |
| Meta developer account | USB mode only | Free; needed to switch on developer mode |
| Android platform-tools (`adb`) | USB mode only | `winget install --id Google.PlatformTools -e` |
| Meta Quest ADB driver | USB mode, if `adb devices` shows nothing | [Oculus ADB drivers](https://developers.meta.com/horizon/downloads/package/oculus-adb-drivers/) |
| Wi-Fi network | Wi-Fi mode only | Headset and PC on the same network, with device-to-device traffic allowed |
| OpenSSL | Wi-Fi mode only | Already installed with Git for Windows (main guide Section 1); the bridge finds it |
| Python package `websockets` | Yes | Not a LeRobot dependency: install it in the LeRobot venv (`uv pip install "websockets>=13"`, Installation Guide step 5.2). The bridge also uses `numpy`, which the venv already has |
| Chrome or Edge on the PC | Optional | Drive the arm from the page's **Desktop test** mode, without a headset (step 4.3) |
| Space | About 1 × 1 m standing or seated, in view of the PC monitor | Clear a guardian boundary in the headset |

Check the LeRobot venv has the two packages the bridge imports:

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\python.exe -c "import websockets, numpy; print('websockets', websockets.__version__, 'numpy', numpy.__version__)"
```

Expected: a version for each, for example `websockets 17.4 numpy 2.2.6`. If `websockets` is missing: `cd $HOME\rebot_lerobot; uv pip install "websockets>=13"`.

## 2. Add the files

This guide adds five files to the project. The Isaac Sim scripts, configs and the main guide's patches are not changed.

| File | Runs in | Role |
|---|---|---|
| `run_so101_vr.bat` | PowerShell | Launcher: runs Isaac Sim's Python on `so101_vr_sim.py` and passes your flags through |
| `scripts\so101_vr_sim.py` | Isaac Sim Python | Subclass of `SO101Teleop`: VR input, IK, VR buttons, status back to the headset, self-test |
| `scripts\so101_vr_bridge.py` | LeRobot venv | Serves the page and WebSocket, maps controller frames to command packets, relays status and haptics |
| `scripts\so101_vr_protocol.py` | Both | Shared code with no Isaac Sim or LeRobot imports: packet format, frame conversion, clutch and buttons, IK solver, scripted test motion |
| `scripts\vr\so101_vr.html` | Quest Browser | WebXR page: passthrough session, controller tracking, haptics, status bars |

If you received them as files, copy them into `%USERPROFILE%\rebot-arm-dli-isaacsim` at the paths above. Otherwise create each one from **Appendix A** (copy the block into a new file with that exact name; the `scripts\vr` folder must be created first). Then check:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
Get-ChildItem run_so101_vr.bat, scripts\so101_vr_*.py, scripts\vr\so101_vr.html | Unblock-File
Get-ChildItem run_so101_vr.bat, scripts\so101_vr_*.py, scripts\vr\so101_vr.html | Select-Object Name, Length
```

Expected: five file names. `Unblock-File` stops Windows treating downloaded files as untrusted.

## 3. Prepare the Quest 3

### 3.1 Headset basics (both modes)

1. Update the headset (**Settings → General → Software update**) and the Quest Browser.
2. Pair both controllers and charge them. The right controller drives the arm; the left one is only used to cancel an episode.
3. Set up a **stationary** or small room-scale boundary where you can see the PC monitor. With passthrough you watch Isaac Sim on the monitor through the headset.

### 3.2 USB mode: developer mode and `adb` (once)

1. **Developer account.** Sign in at the [Meta Horizon developer dashboard](https://developers.meta.com/horizon/) with the Meta account used on the headset, and create or join a developer organization (any name). Verify the account if the dashboard asks.
2. **Turn on developer mode.** In the **Meta Horizon** phone app: **Menu → Devices →** your Quest 3 **→ Headset settings → Developer mode → On** (newer app versions: **Devices → your headset → Developer mode**). Restart the headset.
3. **Install `adb`** on the PC, then close and reopen PowerShell:

```powershell
winget install --id Google.PlatformTools -e
adb version
```

4. **Connect.** Plug the headset into the PC with the data cable. Put on the headset and accept **Allow USB debugging?** (tick **Always allow from this computer**). Then:

```powershell
adb devices
```

Expected: one line ending in `device`, for example `2G0YC1ZF8B0123  device`. If it says `unauthorized`, accept the prompt in the headset. If the list is empty, try another cable or USB port, then install the [Oculus ADB driver](https://developers.meta.com/horizon/downloads/package/oculus-adb-drivers/): unzip it, right-click `usb_driver\android_winusb.inf`, choose **Install**, and replug.

5. **Forward the port** (the launcher's `--vr-adb` flag does this for you on every start):

```powershell
adb reverse tcp:8443 tcp:8443
adb reverse --list
```

Expected: `UsbFfs tcp:8443 tcp:8443` (or similar). The headset's `localhost:8443` now reaches the bridge on the PC. Browsers treat `localhost` as secure, which WebXR requires, so no certificate is needed. Redo this after unplugging or restarting the headset.

### 3.3 Wi-Fi mode: firewall and certificate (once)

1. Put the PC and the headset on the same Wi-Fi network. Make it a **Private** network on the PC (**Settings → Network & internet → Wi-Fi → your network → Private network**).
2. Allow the bridge's port through Windows Firewall. In **PowerShell as Administrator**:

```powershell
New-NetFirewallRule -DisplayName "SO-101 VR bridge (TCP 8443)" -Direction Inbound -Protocol TCP -LocalPort 8443 -Action Allow -Profile Private
```

   If Windows later asks whether to allow `python.exe` on private networks, choose **Allow**.
3. The first `--vr-https` launch creates a self-signed certificate in `%USERPROFILE%\.so101_vr\` with OpenSSL from Git for Windows. WebXR only runs on secure (HTTPS) pages, and a certificate for a LAN address cannot come from a public authority, so the headset will warn once (step 5.2).

## 4. Test without the headset

Run these before your first VR session. They check that the scene, the IK and the bridge work on your PC.

### 4.1 Self-test (headless, about 1–2 minutes)

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101_vr.bat --headless --realtime-renderer --no-dr --vr-selftest 20
```

The bridge plays a scripted controller (a 5 cm circle with up/down, wrist pitch and roll, the trigger opening and closing, and one B-button hold). Isaac Sim follows it for 20 simulated seconds and grades the result. It worked when the end of the log shows:

```text
[vr-selftest] PASS  packets received
[vr-selftest] PASS  arm engaged
[vr-selftest] PASS  IK error p95 < 5 mm
[vr-selftest] PASS  tracking error median < 25 mm
[vr-selftest] PASS  jaw opened and closed
[vr-selftest] PASS  B-hold reset received
[vr-selftest] RESULT: PASS
```

Above the PASS lines it prints the measurements. On the field-test laptop:

```text
[vr-selftest] IK error mm: median 0.05, p95 0.17, max 0.35
[vr-selftest] arm-to-target mm: median 5.0, p95 8.2
[vr-selftest] jaw range deg: -0.0 .. 70.0
```

*IK error* is how far the solved joints put the gripper tip from the target; *arm-to-target* is how far the simulated arm, with its motor drives, actually is from the target (it lags slightly while moving). The earlier line `[ik] Forward kinematics vs physics: gripper error 0.1 mm (OK)` confirms the IK uses the same geometry as PhysX.

The headless self-test never records (headless camera frames freeze on Windows, see the main guide Section 6).

### 4.2 Recording smoke test (window open, about 3 minutes)

The same scripted controller, with the Isaac Sim window open, and the mock also presses **A** at 2.5 s and 7.5 s to record and save one episode. Leave the window alone until it closes itself.

```powershell
cd $HOME\rebot-arm-dli-isaacsim
Remove-Item -Recurse -Force datasets\so101_vials_vr_smoke, datasets\.so101_vials_vr_smoke_staging -ErrorAction SilentlyContinue
.\run_so101_vr.bat --single-viewport --realtime-renderer --no-dr --vr-selftest 15 --vr-selftest-record `
  --dataset-root datasets\so101_vials_vr_smoke `
  --repo-id local/so101_vials_vr_smoke
```

You see the arm start moving about 1.5 s after the scene loads, with status lines `[teleop:LIVE] ... src=QUEST3*` (the `*` means the arm is engaged), then `[vr] A pressed: start recording`, `[vr] A pressed: stop and save the episode`, `[dataset-writer] episode=0, ...`, and finally all checks plus `PASS  A-press episode recorded and saved` and `RESULT: PASS`.

Field-test laptop: `[dataset-writer] episode=0, frames=41`, IK error p95 0.39 mm, arm-to-target median 10.9 mm (the arm lags more with rendering on), and `check_frames.py` reported `front` 14–35 and `external` 4.4–6.8, so the frames were recorded correctly.

Then check the camera frames with the main guide's `check_frames.py` (step 8.1):

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
cd $HOME\rebot_lerobot
python check_frames.py "$HOME\rebot-arm-dli-isaacsim\datasets\so101_vials_vr_smoke" 0
```

`front` and `external` must change well above 2 between checkpoints. Delete `datasets\so101_vials_vr_smoke` afterwards; it is only a test.

To just watch the scripted motion without recording or grading: `.\run_so101_vr.bat --single-viewport --realtime-renderer --vr-mock --no-recording` (close the window to stop).

### 4.3 Optional: drive the arm from the web page on the PC

The page has a **Desktop test (no headset)** mode: the keyboard plays the right controller, and the page sends the same messages a Quest would, through the real bridge. Use it to check the whole chain (page → bridge → Isaac Sim → status back) before you put on the headset.

1. Start Isaac Sim with the real bridge (no `--vr-mock`): `.
un_so101_vr.bat --single-viewport --realtime-renderer --no-recording`. Wait for the scene to load.
2. In Chrome or Edge on the PC, open `http://localhost:8443` (press **Ctrl+F5** if you opened it before an update). Within a second or two the page shows **Bridge: connected** and **Isaac Sim: idle | saved 0 | in rack 0/3**.
   - **No immersive XR support** on the button is expected: a desktop browser has no headset. Ignore it.
   - **Isaac Sim: offline** that does not clear means Isaac Sim is not running or still loading.
3. Click **Desktop test (no headset)**. A key table appears, and **Controller:** changes to **tracked**.
4. Click once on an empty part of the page so it has keyboard focus, and keep the Isaac Sim window visible next to the browser.
5. Hold **Space** (grip) and press **W** for a second: the arm reaches forward. Release Space to stop following.

| Key | Quest equivalent | What it does |
|---|---|---|
| **Space** (hold) | Grip | Engage: the arm follows the moves below while held; release to re-position without moving the arm |
| **W** / **S** | Move hand forward / back | Gripper moves away from / toward the robot base |
| **A** / **D** | Move hand left / right | Gripper moves to the operator's left / right |
| **R** / **F** | Move hand up / down | Gripper rises / lowers |
| **Shift** + move | — | Slow movement (4 cm/s instead of 15 cm/s) |
| **I** / **K** | Tilt controller | Gripper pitches up / down |
| **J** / **L** | Twist controller | Wrist rolls left / right |
| **X** (hold) | Trigger | Close the jaw (release to open) |
| **1** | A | Start / stop recording |
| **2** (hold 1 s) | B | Reset the scene |
| **3** | Thumbstick click | Precision mode on / off |
| **4** (hold 1 s) | Left X | Cancel the episode |

The line under the key table shows the virtual hand's offset, tilt and roll, and whether grip and jaw are held. Click **Desktop test** again to stop; the arm holds its pose. The page does not draw a 3D view: watch the arm in the Isaac Sim window.

Desktop mode is for checking the setup. It also records valid episodes (start without `--no-recording` and press **1**), but keyboard motion is slow and stiff, so record real datasets with the headset.

## 5. First VR session

### 5.1 USB mode

1. Plug in the headset (`adb devices` shows `device`).
2. Start Isaac Sim and the bridge, with the port forward:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101_vr.bat --vr-adb --single-viewport --realtime-renderer --no-recording
```

   Wait for the bridge banner:

```text
[vr-bridge] adb reverse tcp:8443 -> PC tcp:8443 is active
============================================================================
  Meta Quest 3 -> Isaac Sim: open this page in the Quest Browser
    USB   : http://localhost:8443   (after: adb reverse tcp:8443 tcp:8443)
```

3. Put on the headset, open the **Browser** app and go to `http://localhost:8443`. Bookmark it.
4. The page shows **Bridge: connected** and **Isaac Sim: idle | saved 0 | in rack 0/3**. Press **Enter VR (passthrough)** and allow the permission prompt if one appears.

### 5.2 Wi-Fi mode

1. Start with HTTPS:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101_vr.bat --vr-https --single-viewport --realtime-renderer --no-recording
```

2. The banner prints the address, for example `Wi-Fi : https://192.168.1.50:8443`. Open it in the Quest Browser.
3. The browser warns that the connection is not private (the certificate is self-signed). Choose **Advanced → Proceed to 192.168.1.50 (unsafe)**. This is your own PC on your own network; the warning appears once per headset and address.
4. Continue as in step 5.1 item 4.

If your PC's address changes, delete `%USERPROFILE%\.so101_vr` so the next launch makes a certificate for the new address.

### 5.3 What you see and the first moves

In passthrough you see your room and the PC monitor showing Isaac Sim. Two small bars float near the top of your view:

| Bar | Colour | Meaning |
|---|---|---|
| Top | grey | Connected, not recording |
| Top | red | Recording |
| Top | green (2 s) | Success: all vials stable in the rack |
| Top | purple | Isaac Sim is not answering (still loading, or stopped) |
| Bottom | yellow | Arm engaged (grip held) |
| Bottom | cyan | Arm engaged, precision mode |

Try this with the right controller:

1. Hold the controller in front of you, **squeeze and hold the grip** (middle-finger button). The bottom bar turns yellow and you feel a short tick.
2. Move your hand 10 cm forward, left, up: the gripper moves the same way, the same distance.
3. Tilt the controller tip down: the gripper tilts down. Twist your wrist: the gripper rolls.
4. **Release the grip.** The arm stops. Move your hand back to a comfortable spot and squeeze again to continue from where the arm is (like lifting a mouse).
5. **Pull the trigger** to close the jaw; release it to open. The trigger works whether or not the grip is held.

Directions are relative to the way you **face when you squeeze the grip**: "forward" is away from you, which is the robot's forward when you stand behind it, as in the main viewport's default camera. If you face the robot from the front instead, add `--vr-yaw-offset-deg 180`.

## 6. Controls

| Controller | Action | Same as key |
|---|---|---|
| Right **grip** (hold) | Clutch: the gripper tip follows your hand; release to freeze the arm | — |
| Right **trigger** | Close the jaw (analog; release to open) | G (toggle) |
| Right **A** (press) | Start recording / stop and save the episode | S |
| Right **B** (hold 1 s) | Reset the scene and randomise the vials | R |
| Right **thumbstick** (click) | Precision mode on/off (motion × 0.4) | B (step size) |
| Left **X** (hold 1 s) | Cancel (discard) the current episode | C |

The holds prevent accidental resets and discards. A long haptic buzz confirms a hold. With `--vr-hand left`, the left controller drives the arm (X records, Y resets) and the right **A** (hold) cancels.

As with **R** on the keyboard, a reset while recording first **saves** the episode. Press **A** to stop, or hold left **X** to discard, before resetting.

The keyboard still works in the Isaac Sim window (main guide Appendix A.3), so a helper at the PC can press keys while you wear the headset. **Y** switches to keyboard mode; the VR arm control pauses until Y is pressed again.

## 7. Record a dataset

### 7.1 Start a session

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101_vr.bat --vr-adb --single-viewport --realtime-renderer `
  --dataset-root datasets\so101_vials_vr `
  --repo-id local/so101_vials_vr `
  --task-name "Put the three vials into the vial rack"
```

For Wi-Fi, replace `--vr-adb` with `--vr-https`. Always record **with the Isaac Sim window open**: never add `--headless` (the launcher refuses it unless `--no-recording` is given). The `--dataset-root` rules from main guide step 6.1 apply: same folder = add episodes, do not create the folder yourself.

### 7.2 Each episode

1. **B (hold)**: reset and randomise the vials. Wait until they settle.
2. Move the gripper above the first vial (grip held) with the jaw open.
3. **A**: start recording. The top bar turns red, and Isaac Sim prints `[vr] A pressed: start recording`.
4. Do the task: approach, close the trigger around a vial, lift, place it in the rack, open the trigger. Repeat for all three. Move smoothly; avoid pauses with the grip released while recording, which add idle frames.
5. When the top bar flashes green (success), press **A** to stop and save. The terminal shows `[dataset-writer] episode=N, frames=...`, then `[dataset] Episode saved`.
6. A failed attempt: hold left **X** to discard it, then B to reset.

Aim for 50 or more consistent, successful episodes for ACT (main guide Appendix C.7).

### 7.3 Check, view and train

Use the main guide's tools with the new folder name:

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
cd $HOME\rebot_lerobot
python check_frames.py "$HOME\rebot-arm-dli-isaacsim\datasets\so101_vials_vr" 0

lerobot-dataset-viz `
  --repo-id local/so101_vials_vr `
  --root "$HOME\rebot-arm-dli-isaacsim\datasets\so101_vials_vr" `
  --mode local --episode-index 0
```

`check_frames.py` must show `front` and `external` changes well above 2 (main guide step 8.1). Then train exactly as in main guide Section 9 / step 9.1:

```powershell
lerobot-train `
  --policy.type=act `
  --policy.device=cuda `
  --policy.use_amp=true `
  --policy.push_to_hub=false `
  --dataset.repo_id=local/so101_vials_vr `
  "--dataset.root=$HOME\rebot-arm-dli-isaacsim\datasets\so101_vials_vr" `
  "--output_dir=$HOME\rebot_lerobot\outputs\train\act_so101_vr" `
  --steps=20000 --batch_size=8 --num_workers=4
```

Close Isaac Sim before training on an 8 GB GPU. Run the trained policy in Isaac Sim with main guide Section 11; the policy cannot tell whether its data came from the leader arm or the headset.

## 8. Tuning flags

All flags of `run_so101.bat` (main guide) also work with `run_so101_vr.bat`. These are added:

| Flag | Default | Use |
|---|---|---|
| `--vr-adb` | off | Run `adb reverse tcp:8443 tcp:8443` at start (USB mode) |
| `--vr-https` | off | Serve HTTPS for Wi-Fi mode (self-signed certificate) |
| `--vr-web-port` | 8443 | Page and WebSocket port (change the firewall rule and `adb reverse` to match) |
| `--vr-udp-port` | 5017 | Bridge → Isaac Sim command port |
| `--vr-hand` | right | Controller that drives the arm |
| `--vr-scale` | 1.0 | Hand-to-gripper scale; 0.5 halves every motion for fine work |
| `--vr-yaw-offset-deg` | 0 | 0 = you stand behind the robot; 180 = you face it from the front; 90 / -90 = from the side |
| `--vr-min-z` | 0.015 | Lowest gripper-tip height in metres (table top ≈ 0) |
| `--vr-max-z` | 0.40 | Highest gripper-tip height |
| `--vr-max-reach` | 0.40 | Largest horizontal distance of the tip from the robot base |
| `--vr-roll-sign` | auto | Wrist roll direction; `auto` reads it from the USD model. Use `1` or `-1` if the wrist rolls the wrong way |
| `--vr-mock` | off | Scripted controller instead of the headset |
| `--vr-selftest SECONDS` | off | Mock run that ends with PASS/FAIL (adds `--no-recording`) |
| `--vr-selftest-record` | off | With `--vr-selftest` and the window open: also record and save one episode (step 4.2) |
| `--no-start-vr-bridge` | off | Start the bridge yourself in a second terminal (below) |

Precision-mode scale (0.4) and button hold time (1 s) are bridge options. To change them, run the bridge separately:

```powershell
# terminal 1
.\run_so101_vr.bat --no-start-vr-bridge --single-viewport --realtime-renderer
# terminal 2
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
cd $HOME\rebot-arm-dli-isaacsim
python scripts\so101_vr_bridge.py --adb --precision-scale 0.25
```

`python scripts\so101_vr_bridge.py --help` lists every bridge option.

## 9. How it works

### 9.1 The page (`scripts\vr\so101_vr.html`)

- Requests an `immersive-ar` session (passthrough on Quest 3), or `immersive-vr` where AR is not available, with a `local-floor` reference space.
- On every XR frame it reads, for each controller, the **grip pose** (palm position), the **target-ray orientation** (where the controller points), the trigger and grip values and all buttons (`xr-standard` mapping: 0 trigger, 1 grip, 3 thumbstick, 4 A/X, 5 B/Y), plus the headset pose, and sends them as one JSON message.
- Receives haptic pulses and Isaac Sim status from the bridge, and draws the two status bars with scissored clears (no 3D engine needed).
- WebXR only works on secure pages: `http://localhost` (USB mode) or HTTPS (Wi-Fi mode).
- **Desktop test mode** (step 4.3) replaces the XR frame loop with a 60 Hz timer that turns held keys into a virtual right-controller pose, grip, trigger and buttons, and sends the same `xr` message (marked `desktop: true`), so the bridge and Isaac Sim cannot tell it from a headset.

### 9.2 The bridge (`so101_vr_bridge.py` + `VRTeleopMapper` in `so101_vr_protocol.py`)

- Serves the page and the `/ws` WebSocket on one port, so one `adb reverse` or one firewall rule covers both.
- **Clutch:** when the grip goes past 60 % (released below 40 %), it stores an *anchor*: controller position, pitch and roll, and the headset's heading. While held, it sends the displacement from the anchor. Each new squeeze increments `engage_id`, which tells Isaac Sim to take a new anchor on the arm too, so the arm never jumps.
- **Frames:** WebXR uses +Y up and −Z forward; the Isaac Sim scene uses +Z up with the robot reaching toward −Y. The displacement is first rotated by the heading you faced at the squeeze, then mapped to forward/right/up of the robot (`xr_delta_to_world`).
- **Buttons → events:** A press, B held 1 s and left X held 1 s increment cumulative counters `record`, `reset` and `cancel`. Counters, not single messages, survive lost UDP packets: Isaac Sim acts on the difference.
- Sends 60 packets per second while the page streams; if the page stops (headset removed, browser closed), packets stop and Isaac Sim's 0.5 s watchdog holds the arm, exactly as with the leader arm.
- With no controller stream, it sends a small `ping` packet twice per second instead. Isaac Sim answers it with a status packet but does not treat it as a command, so the page shows Isaac Sim's state (and the purple "offline" bar clears) before anyone presses Enter VR.

### 9.3 Isaac Sim side (`so101_vr_sim.py`)

`SO101VRTeleop` subclasses `SO101Teleop`. Besides `setup` (start-up banner, wrist-roll sign) and `shutdown`, it overrides five methods; the rest of the 2,000-line teleop program is reused:

| Method | Leader-arm behaviour | VR behaviour |
|---|---|---|
| `_start_bridge` | Starts `so101_leader_bridge.py` | Opens UDP 5017 and starts `so101_vr_bridge.py` |
| `_recv_latest` | Reads joint packets on UDP 5015 | Reads VR packets (pings only record where to send status), solves IK, returns the same `(joints, follower, leader_raw)` tuple |
| `_handle_keyboard` | Keys | Keys, then VR events (record/reset/cancel), then a status packet to the headset 5× per second |
| `_update_command` | Filters toward the target | Same, and labels the source `QUEST3` |
| `_reset_episode` | Reset and randomise | Same, and drops the VR anchor |

**IK per packet** (`solve_tcp_ik`):

1. At a new squeeze, read the current commanded joints, and compute the gripper tip (7 cm past the gripper link) and the tool pitch with `_fk_tcp`, the forward kinematics `so101_teleop.py` builds from the USD joint frames (checked against PhysX at start-up: the `[ik] Forward kinematics vs physics ... OK` line).
2. Target tip = anchor tip + hand displacement × scale, clamped above the table (`--vr-min-z`) and within reach (`--vr-max-reach`). Target pitch = anchor pitch + controller pitch change.
3. Solve the four joints Rotation, Pitch, Elbow and Wrist_Pitch by damped least squares (up to 10 iterations from the previous solution, numerical Jacobian, tilt weighted 0.1). Out-of-reach targets give the nearest reachable pose instead of a jump.
4. Wrist_Roll = anchor roll + controller roll change (sign read from the USD at start-up).
5. Jaw = 70° (trigger released) to 0° (fully pressed), the same angles as the keyboard mode, so the grasp assist attaches and releases as with the leader.

**What is recorded.** The solved joints are converted to leader units with the project's `rad_to_raw`, so:

- `action` = the commanded joints (IK solution and trigger), in the SO-101 leader's −100…100 range (gripper 0…100);
- `observation.state` = the simulated joints in the same units;
- `observation.images.front` / `external` = the wrist and overhead cameras, 640×480 at 30 FPS.

That is the leader-arm format, so VR and leader-arm episodes from the simulator can share one dataset. The joint-unit caution of main guide step 13.6 only matters when mixing these with **real-arm** recordings.

## 10. Troubleshooting

| Symptom | Fix |
|---|---|
| Page says **WebXR not available** | The page is not on a secure address. USB: open exactly `http://localhost:8443` (not the PC's IP). Wi-Fi: use `https://`, and start with `--vr-https` |
| Page does not load over USB | Run `adb devices` (must say `device`), then `adb reverse tcp:8443 tcp:8443`; redo after every replug or headset restart |
| `adb devices` is empty | Data cable, another USB port, developer mode on, accept **Allow USB debugging** in the headset, install the Oculus ADB driver (step 3.2) |
| Page does not load over Wi-Fi | Same network on both; PC network set to Private; firewall rule from step 3.3; school/office Wi-Fi often blocks device-to-device traffic, so use USB |
| **Bridge: disconnected - retrying** | Isaac Sim (and so the bridge) is not running, or it exited; check the terminal |
| Button says **No immersive XR support** | Normal in a desktop browser (no headset). Use **Desktop test (no headset)** (step 4.3), or open the page in the Quest Browser |
| **Isaac Sim: offline** / purple bar | Isaac Sim is still loading the scene, or it stopped. If it stays offline while the Isaac Sim window is running, the bridge or sim script is older than the page: close Isaac Sim, update all three files from Appendix A, start again and press Ctrl+F5 |
| Desktop test: keys do nothing | Click an empty part of the page first (keyboard focus), and hold **Space** while moving |
| `[vr-bridge] ... (is another bridge already using port 8443?)` | Close the other run (another terminal or a stuck `python.exe`), or use `--vr-web-port 8444` |
| `OSError ... 5017` at Isaac Sim start | Another VR session is still running; close it |
| Arm does not move; bottom bar stays off | Hold the **grip** (side button), not the trigger. Check the terminal line `[ik] ... OK`; with `MISMATCH`, VR arm control is disabled |
| Arm moves the wrong way left/right or forward/back | You are not standing behind the robot: use `--vr-yaw-offset-deg 180` (front) or `90` / `-90` (sides). Squeeze the grip again after turning your body |
| Wrist rolls the opposite way | `--vr-roll-sign -1` (or `1`) |
| Arm stops short of where you point | The target is outside the reach or below `--vr-min-z`; the arm holds the nearest reachable pose. Release, move back, re-squeeze |
| Motion too large or jittery for grasping | Click the thumbstick (precision mode), or start with `--vr-scale 0.5` |
| `[watchdog] Leader data timed out` while wearing the headset | The page stopped streaming: the headset slept or the browser left VR. Press **Enter VR** again |
| `[record-warn] The leader is offline; refusing to start an empty episode` | Recording needs a live VR stream: be in VR (bars visible) before pressing A |
| Frozen camera images in the dataset | It was recorded with `--headless`. Delete it and record with the window open |
| Isaac Sim slow or `packets=` barely rising | Add `--single-viewport --realtime-renderer` (main guide Section 10) |

## 11. Extending this setup

- **Hand tracking instead of controllers.** The page can also read `source.hand` (25 joints per hand): use the wrist joint as the position, thumb-to-index pinch distance as the gripper, and a pinch of the middle finger as the clutch. Add the joints to `handState()` in the page and map them in `VRTeleopMapper.update()`. Controllers are more precise for small vials, so they are the default.
- **Wrist camera inside the headset.** `scripts\so101_obs_link.py` (main guide Section 11) already streams the `front` and `external` images as JPEG over TCP 5016. The bridge could forward them over the WebSocket and the page could show them on a floating panel, so the operator does not need the monitor.
- **Other robots.** Change the joint list, IK chain and jaw angles in `so101_vr_sim.py` (main guide Appendix C). The page, bridge and packet format do not depend on the robot.
- **Real follower arm.** This guide is simulator-only. Driving a real SO-101 from VR needs the IK result sent to `lerobot`'s follower with `max_relative_target` safety limits; test in simulation first.

## Notes and sources

**Tested on 4 Dec 2026** on the field-test laptop of the main guide (Windows 11 Home, RTX 5060 Laptop GPU 8 GB, Isaac Sim 6.2.0, LeRobot venv with Python 3.12, `websockets` 17.4):

- Unit checks of `so101_vr_protocol.py`: controller pitch/roll recovery, WebXR → Isaac Sim frame mapping (including turned headings and `--vr-yaw-offset-deg 180`), clutch and button counters, and the IK solver on a synthetic 5-joint arm (median error 0.25 mm).
- Bridge, USB-mode path: the page served at `http://localhost`, a scripted WebSocket client in place of the headset, 60 commands/s over UDP, status and haptic messages returned.
- Bridge, Wi-Fi path: certificate created with Git for Windows' OpenSSL (address and `localhost` in the certificate), page and `wss://` WebSocket served over HTTPS.
- The page's script passes a JavaScript syntax check.
- Desktop test mode, in headless Chrome driven over the DevTools protocol, against the real bridge and a stand-in for Isaac Sim's UDP side: Bridge connected and Isaac Sim status shown before any input (20 pings answered in 10 s); Space + W/R/A moved the virtual hand 22.5 cm forward, 15.3 cm up, 15 cm left, L rolled it 87°; the bridge sent 60 commands/s with one `engage_id`, the jaw closed with X, and holding 2 sent one reset.
- Step 4.1 headless self-test: PASS (numbers in step 4.1).
- Step 4.2 window-open recording smoke test: PASS, one episode saved through the A button, `check_frames.py` frames OK; the dataset has the same features as leader-arm recordings (`observation.state`, `action`, `front`, `external`, `robot_type` `so101_follower`, 30 FPS).
- Observation: with the window open on this 8 GB laptop, simulated time ran at about a quarter of real time (41 frames, 1.4 simulated seconds, in 5 real seconds). The leader-arm workflow behaves the same, because `so101_teleop.py` limits the window loop to 30 updates per second; recorded episodes therefore play back faster than you moved. A faster GPU narrows the gap.

**Not yet tested:** a real Meta Quest 3 session (USB or Wi-Fi), desktop test mode against a running Isaac Sim (the parts were tested separately), and recording a full VR dataset. The page uses only standard WebXR features the Quest Browser supports (`immersive-ar`, controller gamepads, haptic pulses). Test step 5.1 on one headset before rolling out to learners.

**Sources**

- [Meta: enable developer mode / device setup](https://developers.meta.com/horizon/documentation/native/android/mobile-device-setup/)
- [Meta: Oculus ADB drivers](https://developers.meta.com/horizon/downloads/package/oculus-adb-drivers/)
- [Meta: Immersive Web Emulator](https://developers.meta.com/horizon/blog/webxr-development-immersive-web-emulator/) ([GitHub](https://github.com/meta-quest/immersive-web-emulator)): an alternative to desktop test mode; its repository was archived on 1 Oct 2026, so this guide does not rely on it
- [W3C WebXR Device API](https://www.w3.org/TR/webxr/) and [WebXR Gamepads Module (`xr-standard` mapping)](https://www.w3.org/TR/webxr-gamepads-module-1/)
- [websockets (Python)](https://websockets.readthedocs.io/)
- [Seeed-Projects/rebot-arm-dli-isaacsim](https://github.com/Seeed-Projects/rebot-arm-dli-isaacsim)

## Appendix A. Source code

Create each file with exactly this content and name, inside `%USERPROFILE%\rebot-arm-dli-isaacsim`. Save with UTF-8 (no byte-order mark) or ASCII encoding; for example, in VS Code use **File → New File**, paste, and save under the path shown.

### A.1 `run_so101_vr.bat`

Launcher (PowerShell runs it; Windows line endings are fine). 14 lines.

````bat
@echo off
rem Teleoperate the SO-101 vials scene from a Meta Quest 3 (WebXR) and record LeRobot data.
rem Starts Isaac Sim and the VR bridge; open the printed address in the Quest Browser.
setlocal
if not defined ISAACSIM_ROOT set "ISAACSIM_ROOT=C:\isaacsim"
set "PYTHONUNBUFFERED=1"
if not exist "%ISAACSIM_ROOT%\python.bat" (
  echo [error] Isaac Sim Python was not found: %ISAACSIM_ROOT%\python.bat
  echo [hint] Set ISAACSIM_ROOT to your Isaac Sim folder
  exit /b 1
)
cd /d "%~dp0"
call "%ISAACSIM_ROOT%\python.bat" "%~dp0scripts\so101_vr_sim.py" %*
exit /b %ERRORLEVEL%
````

### A.2 `scripts\so101_vr_protocol.py`

Shared helpers: packets, frame conversion, clutch and buttons, IK, scripted test motion. 525 lines.

````python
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
````

### A.3 `scripts\so101_vr_bridge.py`

Bridge (LeRobot venv): web page + WebSocket server, UDP to Isaac Sim. 380 lines.

````python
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
````

### A.4 `scripts\so101_vr_sim.py`

Isaac Sim side: subclass of SO101Teleop with VR input, IK and self-test. 485 lines.

````python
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
````

### A.5 `scripts\vr\so101_vr.html`

WebXR page for the Quest Browser. 278 lines.

````html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SO-101 VR teleop</title>
<style>
  body { font-family: system-ui, sans-serif; background: #15181c; color: #e8e8e8; margin: 0; padding: 24px; }
  h1 { font-size: 22px; margin: 0 0 12px; }
  button { font-size: 22px; padding: 14px 28px; border-radius: 10px; border: 0; background: #2f7d32; color: #fff; }
  button:disabled { background: #555; }
  #status { margin: 14px 0; font-size: 18px; line-height: 1.6; }
  .ok { color: #7bd88f; } .bad { color: #ff7b72; } .warn { color: #e3b341; }
  table { border-collapse: collapse; font-size: 16px; margin-top: 10px; }
  td { padding: 4px 12px 4px 0; vertical-align: top; }
  td:first-child { font-weight: 600; white-space: nowrap; }
  #desk { background: #3b64a8; margin-left: 12px; }
  #deskhelp { display: none; margin: 10px 0 16px; padding: 10px 14px; border: 1px solid #3b64a8; border-radius: 10px; }
  #deskstate { font-family: monospace; font-size: 16px; margin-top: 6px; color: #e3b341; }
  kbd { background: #333; border-radius: 4px; padding: 1px 6px; font-family: monospace; }
</style>
</head>
<body>
<h1>SO-101 &times; Isaac Sim &mdash; Quest 3 teleoperation</h1>
<button id="enter" disabled>Checking WebXR&hellip;</button>
<button id="desk">Desktop test (no headset)</button>
<div id="deskhelp">
  <b>Desktop test mode:</b> the keyboard acts as the right controller. Keep this page focused (click it), with the Isaac Sim window beside it.
  <table>
    <tr><td><kbd>Space</kbd> (hold)</td><td>Grip: the arm follows the moves below while held</td></tr>
    <tr><td><kbd>W</kbd> <kbd>S</kbd> / <kbd>A</kbd> <kbd>D</kbd> / <kbd>R</kbd> <kbd>F</kbd></td><td>Move the hand forward/back, left/right, up/down (hold <kbd>Shift</kbd> for slow)</td></tr>
    <tr><td><kbd>I</kbd> <kbd>K</kbd> / <kbd>J</kbd> <kbd>L</kbd></td><td>Tilt the gripper up/down, roll it left/right</td></tr>
    <tr><td><kbd>X</kbd> (hold)</td><td>Trigger: close the jaw</td></tr>
    <tr><td><kbd>1</kbd> / <kbd>2</kbd> (hold 1 s) / <kbd>3</kbd> / <kbd>4</kbd> (hold 1 s)</td><td>A record &middot; B reset &middot; thumbstick precision &middot; left X cancel</td></tr>
  </table>
  <div id="deskstate"></div>
</div>
<div id="status">
  <div>Bridge: <span id="ws" class="bad">connecting&hellip;</span></div>
  <div>Isaac Sim: <span id="sim" class="warn">waiting</span></div>
  <div>Controller: <span id="ctl">&ndash;</span></div>
</div>
<table>
  <tr><td>Grip (hold)</td><td>Move the arm: the gripper follows your hand. Release to stop and re-position your hand.</td></tr>
  <tr><td>Trigger</td><td>Close the gripper (release to open).</td></tr>
  <tr><td>A (press)</td><td>Start / stop recording (saves the episode).</td></tr>
  <tr><td>B (hold 1 s)</td><td>Reset the scene and randomise the vials.</td></tr>
  <tr><td>Thumbstick click</td><td>Precision mode on/off (smaller, slower motion).</td></tr>
  <tr><td>Left X (hold 1 s)</td><td>Cancel (discard) the current episode.</td></tr>
  <tr><td>Bars in view</td><td>Top: red = recording, green = success, grey = idle, purple = Isaac Sim offline.<br>Bottom: yellow = arm engaged, cyan = engaged in precision mode.</td></tr>
</table>
<canvas id="gl" style="display:none"></canvas>
<script>
"use strict";
const $ = (id) => document.getElementById(id);
const wsUrl = (location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/ws";
let ws = null;
let status = { sim_online: false, sim: {}, engaged: false, precision: false };
let successUntil = 0;
let lastSuccess = false;

function connect() {
  ws = new WebSocket(wsUrl);
  ws.onopen = () => {
    $("ws").textContent = "connected"; $("ws").className = "ok";
    ws.send(JSON.stringify({ type: "hello", agent: navigator.userAgent }));
  };
  ws.onclose = () => {
    $("ws").textContent = "disconnected - retrying"; $("ws").className = "bad";
    setTimeout(connect, 1000);
  };
  ws.onerror = () => ws.close();
  ws.onmessage = (event) => {
    let msg; try { msg = JSON.parse(event.data); } catch (e) { return; }
    if (msg.type === "status") { status = msg; showStatus(); }
    else if (msg.type === "haptic") { pulse(msg.hand, msg.intensity, msg.ms); }
  };
}

function showStatus() {
  const s = status.sim || {};
  if (status.sim_online) {
    $("sim").textContent = (s.recording ? "RECORDING" : "idle") +
      ` | saved ${s.episodes_saved || 0} | in rack ${s.in_rack || 0}/${s.targets || 0}` +
      (s.success ? " | SUCCESS" : "") + (s.mode === "keyboard" ? " | keyboard mode (press Y in Isaac Sim)" : "");
    $("sim").className = s.recording ? "bad" : "ok";
  } else { $("sim").textContent = "offline"; $("sim").className = "warn"; }
  $("ctl").textContent = (status.tracking ? "tracked" : "not tracked") +
    (status.engaged ? ", ENGAGED" : "") + (status.precision ? ", precision" : "") +
    `, gripper ${Math.round(100 * (status.gripper || 0))}%`;
  if (s.success && !lastSuccess) successUntil = performance.now() + 2000;
  lastSuccess = !!s.success;
}

// ---------------------------------------------------------------- WebXR
let session = null, refSpace = null, gl = null, mode = "immersive-vr";
const inputs = { left: null, right: null };

async function init() {
  connect();
  const button = $("enter");
  if (!navigator.xr) { button.textContent = "WebXR not available (use https:// or localhost)"; return; }
  if (await navigator.xr.isSessionSupported("immersive-ar")) mode = "immersive-ar";
  else if (!(await navigator.xr.isSessionSupported("immersive-vr"))) { button.textContent = "No immersive XR support"; return; }
  button.textContent = mode === "immersive-ar" ? "Enter VR (passthrough)" : "Enter VR";
  button.disabled = false;
  button.onclick = () => (session ? session.end() : start());
}

// ------------------------------------------- Desktop test mode (no headset)
// Simulates the right controller with the keyboard and sends the same "xr"
// messages as a headset, so the bridge and Isaac Sim cannot tell the
// difference.  WebXR frame: +x right, +y up, -z forward.
const DESK_KEYS = new Set(["KeyW", "KeyA", "KeyS", "KeyD", "KeyR", "KeyF", "KeyI", "KeyK", "KeyJ", "KeyL",
  "Space", "KeyX", "Digit1", "Digit2", "Digit3", "Digit4", "ShiftLeft", "ShiftRight"]);
const START = [0.2, 1.0, -0.3];
const desk = { on: false, keys: new Set(), p: START.slice(), pitch: 0, roll: 0, last: 0, raf: 0 };
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
function qmul(a, b) {
  return [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
          a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
          a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
          a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
}
function qaxis(x, y, z, angle) { const s = Math.sin(angle / 2); return [x * s, y * s, z * s, Math.cos(angle / 2)]; }

window.addEventListener("keydown", (e) => {
  if (!desk.on || !DESK_KEYS.has(e.code)) return;
  e.preventDefault(); desk.keys.add(e.code);
});
window.addEventListener("keyup", (e) => {
  if (!desk.on || !DESK_KEYS.has(e.code)) return;
  e.preventDefault(); desk.keys.delete(e.code);
});
window.addEventListener("blur", () => desk.keys.clear());  // no stuck keys

function toggleDesktop() {
  desk.on = !desk.on;
  desk.keys.clear();
  $("desk").textContent = desk.on ? "Stop desktop test" : "Desktop test (no headset)";
  $("deskhelp").style.display = desk.on ? "block" : "none";
  $("desk").blur();  // Space must not re-click the button
  if (desk.on) { desk.last = performance.now(); desk.raf = requestAnimationFrame(deskFrame); }
  else cancelAnimationFrame(desk.raf);
}
$("desk").onclick = toggleDesktop;

function deskFrame(now) {
  if (!desk.on) return;
  desk.raf = requestAnimationFrame(deskFrame);
  const dt = Math.min(0.1, (now - desk.last) / 1000);
  desk.last = now;
  const k = (code) => (desk.keys.has(code) ? 1 : 0);
  const speed = k("ShiftLeft") || k("ShiftRight") ? 0.04 : 0.15;  // m/s
  desk.p[0] += speed * dt * (k("KeyD") - k("KeyA"));
  desk.p[1] += speed * dt * (k("KeyR") - k("KeyF"));
  desk.p[2] += speed * dt * (k("KeyS") - k("KeyW"));
  desk.pitch = clamp(desk.pitch + dt * (k("KeyI") - k("KeyK")), -1.4, 1.4);
  desk.roll = clamp(desk.roll + 1.5 * dt * (k("KeyL") - k("KeyJ")), -2.5, 2.5);
  const q = qmul(qaxis(1, 0, 0, desk.pitch), qaxis(0, 0, 1, -desk.roll));
  const grip = k("Space"), trigger = k("KeyX");
  const right = { p: desk.p.slice(), q, rq: q, trigger, squeeze: grip,
    buttons: [!!trigger, !!grip, false, !!k("Digit3"), !!k("Digit1"), !!k("Digit2"), false], axes: [0, 0, 0, 0] };
  const left = { p: [-0.2, 1.0, -0.3], q: [0, 0, 0, 1], rq: [0, 0, 0, 1], trigger: 0, squeeze: 0,
    buttons: [false, false, false, false, !!k("Digit4"), false, false], axes: [0, 0, 0, 0] };
  send({ type: "xr", t: now / 1000, desktop: true, head: { p: [0, 1.6, 0], q: [0, 0, 0, 1] }, hands: { left, right } });
  const cm = (i) => (100 * (desk.p[i] - START[i])).toFixed(1);
  const deg = (r) => (r * 180 / Math.PI).toFixed(0);
  $("deskstate").textContent = `hand offset cm: right ${cm(0)}, up ${cm(1)}, back ${cm(2)} | pitch ${deg(desk.pitch)}° roll ${deg(desk.roll)}° | ` +
    (grip ? "GRIP (arm follows)" : "grip released (arm holds)") + (trigger ? " | JAW CLOSED" : "");
}

async function start() {
  session = await navigator.xr.requestSession(mode, { optionalFeatures: ["local-floor"] });
  gl = $("gl").getContext("webgl", { xrCompatible: true, alpha: true, antialias: false });
  await gl.makeXRCompatible();
  session.updateRenderState({ baseLayer: new XRWebGLLayer(session, gl) });
  try { refSpace = await session.requestReferenceSpace("local-floor"); }
  catch (e) { refSpace = await session.requestReferenceSpace("local"); }
  session.addEventListener("inputsourceschange", updateInputs);
  session.addEventListener("end", () => {
    session = null; $("enter").textContent = "Enter VR";
    send({ type: "session", state: "ended" });
  });
  updateInputs();
  $("enter").textContent = "Exit VR";
  send({ type: "session", state: "started", mode });
  session.requestAnimationFrame(onFrame);
}

function updateInputs() {
  inputs.left = inputs.right = null;
  for (const source of session.inputSources) {
    if (source.gamepad && (source.handedness === "left" || source.handedness === "right")) {
      inputs[source.handedness] = source;
    }
  }
}

function send(msg) {
  if (ws && ws.readyState === WebSocket.OPEN && ws.bufferedAmount < 65536) ws.send(JSON.stringify(msg));
}

function poseOf(frame, space) {
  if (!space) return null;
  const pose = frame.getPose(space, refSpace);
  if (!pose) return null;
  const t = pose.transform;
  return { p: [t.position.x, t.position.y, t.position.z],
           q: [t.orientation.x, t.orientation.y, t.orientation.z, t.orientation.w] };
}

function handState(frame, source) {
  if (!source) return null;
  const grip = poseOf(frame, source.gripSpace);
  const ray = poseOf(frame, source.targetRaySpace);
  const pad = source.gamepad;
  return {
    p: grip ? grip.p : (ray ? ray.p : null),
    q: grip ? grip.q : null,
    rq: ray ? ray.q : null,
    trigger: pad.buttons[0] ? pad.buttons[0].value : 0,
    squeeze: pad.buttons[1] ? pad.buttons[1].value : 0,
    buttons: pad.buttons.map((b) => b.pressed),
    axes: Array.from(pad.axes),
  };
}

function pulse(hand, intensity, ms) {
  const source = inputs[hand];
  const actuator = source && source.gamepad && source.gamepad.hapticActuators && source.gamepad.hapticActuators[0];
  if (actuator && actuator.pulse) actuator.pulse(intensity, ms);
}

function onFrame(time, frame) {
  session.requestAnimationFrame(onFrame);
  const viewer = frame.getViewerPose(refSpace);
  const head = viewer ? { p: [viewer.transform.position.x, viewer.transform.position.y, viewer.transform.position.z],
    q: [viewer.transform.orientation.x, viewer.transform.orientation.y, viewer.transform.orientation.z, viewer.transform.orientation.w] } : null;
  send({ type: "xr", t: time / 1000, head,
         hands: { left: handState(frame, inputs.left), right: handState(frame, inputs.right) } });
  draw(viewer);
}

// Status bars drawn with scissored clears: no shaders needed.
function draw(viewer) {
  const layer = session.renderState.baseLayer;
  gl.bindFramebuffer(gl.FRAMEBUFFER, layer.framebuffer);
  gl.disable(gl.SCISSOR_TEST);
  if (mode === "immersive-ar") gl.clearColor(0, 0, 0, 0); else gl.clearColor(0.08, 0.09, 0.1, 1);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  if (!viewer) return;
  const s = status.sim || {};
  let top = [0.45, 0.45, 0.45];
  if (!status.sim_online) top = [0.6, 0.2, 0.8];
  else if (performance.now() < successUntil) top = [0.1, 0.85, 0.2];
  else if (s.recording) top = [0.9, 0.1, 0.1];
  const bottom = status.engaged ? (status.precision ? [0.1, 0.8, 0.9] : [0.95, 0.8, 0.1]) : null;
  gl.enable(gl.SCISSOR_TEST);
  for (const view of viewer.views) {
    const vp = layer.getViewport(view);
    bar(vp, 0.74, top);
    if (bottom) bar(vp, 0.70, bottom);
  }
  gl.disable(gl.SCISSOR_TEST);
}

function bar(vp, yFrac, rgb) {
  const w = Math.round(vp.width * 0.16), h = Math.max(4, Math.round(vp.height * 0.012));
  gl.scissor(Math.round(vp.x + vp.width * 0.5 - w / 2), Math.round(vp.y + vp.height * yFrac), w, h);
  gl.clearColor(rgb[0], rgb[1], rgb[2], 0.85);
  gl.clear(gl.COLOR_BUFFER_BIT);
}

init();
</script>
</body>
</html>
````
