# SO-ARM101 × Isaac Sim × Meta Quest 3 — VR Teleoperation Add-on (Windows 11)

2 Dec 2026 · Wee Chee Hong

## Overview

This add-on lets a learner drive the simulated SO-101 in Seeed's Isaac Sim project with a **Meta Quest 3 controller** instead of the leader arm, and record LeRobot datasets the same way. It is option B from the concept diagram: a custom **VR bridge** on the PC.

It builds on the *SO-ARM101 × Isaac Sim — Windows 11 Setup Guide*. Finish that guide's Sections 1–4 and 8 first. **Nothing in Seeed's project is changed.** You add six files, and the Quest bridge takes the place of `so101_leader_bridge.py`.

```text
Quest 3 (Quest Browser, WebXR page)
   | right controller pose + buttons, about 72 times/s, over Wi-Fi (wss://<PC-IP>:8443/ws)
   v
so101_quest_bridge.py   (LeRobot venv, NEW)
   1 clutch: move only while the grip is held
   2 hand pose -> gripper target (position + tool pitch + wrist roll)
   3 IK -> 6 joint angles, safety limits
   4 send the same UDP packet as the leader bridge (127.0.0.1:5015, 60 Hz)
   v
so101_teleop.py (Isaac Sim, UNCHANGED) -> recorder -> dataset_writer_so101.py -> LeRobot dataset
```

| Component | Runs in | New or Seeed | What it does |
|---|---|---|---|
| `scripts\quest_web\index.html` | Quest Browser | New | WebXR page: reads both controllers and the headset pose every frame and sends them to the bridge. Passthrough mode lets the learner see the PC monitor. |
| `scripts\so101_quest_bridge.py` | LeRobot venv | New | HTTPS + WebSocket server, clutch, target pose, IK, safety, UDP sender. Also has a `--mock` mode with no headset. |
| `scripts\so101_quest_kinematics.py` | LeRobot venv | New | SO-101 forward and inverse kinematics, the same chain `so101_teleop.py` uses. |
| `scripts\quest_ws_probe.py` | LeRobot venv | New | Pretends to be a Quest over Wi-Fi, to test the web path without a headset. |
| `config\quest_config_so101.json` | — | New | Tuning: scale, smoothing, directions, gripper angles, button keys. |
| `run_so101_quest.bat` | — | New | Starts the bridge with the LeRobot venv's Python. |
| `run_so101.bat --no-start-bridge` | Isaac Sim Python | Seeed (your step 4.3 launcher) | Starts Isaac Sim without the leader bridge, so the Quest bridge can feed it. |

**What was tested, and what was not.** In a Linux cloud workspace (Python 3.12 and 3.13): the kinematics against an independent matrix calculation; the IK on 300 random poses (median error 0.1 mm); the six-phase axis test; the HTTPS page and WebSocket path with an **emulated Quest 3** (Meta's IWER emulator in Chromium) driving the bridge end to end; and every UDP packet decoded by Seeed's own `decode_payload()`. **Not yet tested:** Windows 11, a real Quest 3, the real Isaac Sim scene, and the Quest-button key presses (`--quest-keys`). Run Sections 4 and 6 on one lab PC before class.

### How to read the steps

From Section 4 on, each step starts with a tag that says who does it and where:

| Tag | Meaning |
|---|---|
| **[PC]** | Type or click on the computer: PowerShell, the Isaac Sim window, Windows Settings |
| **[HEADSET]** | Look or select inside the Quest 3: menus and the browser. To select something, point the right controller's ray at it and pull the **trigger**. |
| **[HANDS]** | A physical action: plug in, put on, hold, squeeze, move |
| **[PARTNER]** | The second learner, sitting at the PC while the operator wears the headset |

Sections 2–6 need only the PC. The headset is used from Section 7.

## Files and folders

```text
C:\Users\<you>\
├── rebot-arm-dli-isaacsim\
│   ├── run_so101_quest.bat                 ← NEW (launcher for the bridge)
│   ├── config\quest_config_so101.json      ← NEW (tuning)
│   ├── quest_cert\                         ← created on first run (self-signed certificate)
│   └── scripts\
│       ├── so101_quest_bridge.py           ← NEW
│       ├── so101_quest_kinematics.py       ← NEW
│       ├── quest_ws_probe.py               ← NEW
│       └── quest_web\index.html            ← NEW
└── rebot_lerobot\.venv\                    ← gets aiohttp, cryptography, usd-core (Section 2)
```

The bridge sits in `scripts\` next to `so101_protocol.py`, because it imports Seeed's packet format from there.

## 1. Before you start

### 1.1 Checklist

| Need | Check |
|---|---|
| Seeed Windows guide Sections 1–4 done, including step 4.7 | `.\run_so101.bat --headless --realtime-renderer --test` passes (Seeed guide Section 8) |
| Robot asset pulled with Git LFS | Seeed guide Section 3 check prints `PXR-USDC` |
| Meta Quest 3 headset, its USB-C charging cable and power adapter | Charge the headset before the lab: its light turns green when full |
| Two Touch Plus controllers, each with an AA battery | In the headset, each controller shows a pointer ray |
| Headset already set up with a Meta account (once, by the lecturer, with the Meta Horizon phone app) | The headset reaches its home screen |
| PC and Quest on the **same Wi-Fi**, which allows device-to-device traffic | Campus Wi-Fi often blocks it; use a lab router in the same room |
| Laptop plugged into its charger | Isaac Sim slows down on battery power |
| Two learners per station | One operator wears the headset; one partner works the PC and presses S, R, C |
| Clear floor space: an arm's reach all round the operator, with no chairs, bags or cables | The operator can stretch both arms without touching anything |

The **SO-101 leader arm is not used** in this add-on. It can stay unplugged.

### 1.2 Station layout

```text
                 [ PC monitor ]   Isaac Sim window maximised, at eye height, about 1 m away
                       ^
                       |  operator faces the monitor, as if standing behind the simulated robot
              ( OPERATOR, standing, in the clear space )
   [ PARTNER at the keyboard, beside the desk ]          [ Wi-Fi router in the same room ]
```

- **Light:** keep the room evenly lit. The Quest tracks its controllers with the cameras on the front of the headset. Very dark rooms, or strong sunlight on the controllers, make tracking jump.
- **Monitor:** passthrough video is less sharp than your eyes. Use a large monitor, maximise the Isaac Sim window, and stand close enough to see the arm clearly.

### 1.3 Quest 3 parts used in this lab

| Part | Where | Used for |
|---|---|---|
| Power button | Side of the headset | Hold to turn on or off; tap to wake or sleep |
| USB-C port | Side of the headset | Charging |
| Lens spacing wheel | Underside of the headset, bottom left | Turn until text looks sharp |
| Eye-relief buttons | Inside, next to the lenses | Move the lenses further from the face (for glasses) |
| Side straps and top strap | Head strap | Fit: snug, with the weight off the face |
| Front cameras | Front of the headset | Tracking and passthrough: keep them uncovered and clean |
| **Meta button** (oval logo) | Right controller, face | Tap: open the Quest menu. Point forward and **press and hold**: reset the view. |
| Menu button (three lines) | Left controller, face | Hold together with the Meta button to turn the controllers on |
| **A**, **B** / **X**, Y | Right / left controller, face | With `--quest-keys`: A = start/stop recording, B = cancel, X = reset |
| **Trigger** | Under the index finger | Select in menus; closes the robot's gripper |
| **Grip** | Side of the handle, under the middle finger | The clutch: hold it to make the robot follow your hand |
| Thumbstick | Controller face | Not used |
| Wrist strap | Bottom of each controller | Always around the wrist |

**How to hold the right controller:** wrap your hand around the handle. Rest your thumb on the flat face (not on A or B), your index finger on the trigger, and your middle finger on the grip. The **rest position** is elbow bent, hand in front of your chest. Every movement starts from there.

### 1.4 Safety and hygiene

- Wear both wrist straps, tightened.
- The partner watches the operator's surroundings and calls out if they get close to furniture or people.
- If you feel dizzy or uncomfortable, stop, take the headset off and sit down. Take regular breaks.
- Never leave the headset where sunlight can shine into the lenses. The lenses focus sunlight and can burn the displays.
- Between learners, wipe the facial interface and controllers with an alcohol-free antibacterial wipe. Clean the lenses only with a dry microfibre cloth.

## 2. Install the extra Python packages

**Why:** the bridge serves the Quest page over HTTPS (`aiohttp`), makes its own certificate (`cryptography`), and reads the robot's exact joint frames from the scene (`usd-core`). Everything goes into the LeRobot venv; Isaac Sim's Python is not touched.

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
cd $HOME\rebot_lerobot
uv pip install aiohttp cryptography usd-core
python -c "import aiohttp, cryptography, numpy; from pxr import Usd; print('Quest bridge packages OK')"
```

Expected: `Quest bridge packages OK`.

`usd-core` is optional but recommended. Without it, the bridge uses a built-in SO-101 table instead, and the axis test in Section 4 becomes essential.

## 3. Add the Quest kit to the project

Save `so101_quest_kit.zip` (provided with this guide) to Downloads, then:

```powershell
Expand-Archive -Path "$HOME\Downloads\so101_quest_kit.zip" -DestinationPath "$HOME\rebot-arm-dli-isaacsim" -Force
cd $HOME\rebot-arm-dli-isaacsim
$kit = "run_so101_quest.bat", "config\quest_config_so101.json", "scripts\so101_quest_bridge.py", "scripts\so101_quest_kinematics.py", "scripts\quest_ws_probe.py", "scripts\quest_web\index.html"
Get-ChildItem $kit | Unblock-File
Get-ChildItem $kit | Select-Object Name
```

Expected: six file names. `Unblock-File` stops Windows treating the downloaded files as untrusted. The zip only adds files; it does not overwrite any Seeed file. (The same six files are printed in full in Appendix A if you prefer to create them by hand.)

## 4. Test without a headset (mock mode)

This checks the whole PC side: bridge → UDP → Isaac Sim. It also confirms that each hand direction moves the simulated arm the right way.

**[HANDS]** No headset and no leader arm are needed for Sections 4–6. Leave the headset on its charger.

### 4.1 Terminal 1 — start Isaac Sim without the leader bridge

**[PC]** Open PowerShell (this is Terminal 1) and run:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101.bat --no-start-bridge --single-viewport --realtime-renderer --no-recording
```

**What this does:** `run_so101.bat` is the Seeed launcher from your Seeed guide (step 4.3). It starts the **simulator**: Isaac Sim's Python runs `scripts\so101_teleop.py`, which opens the vial scene, listens for joint targets on UDP `127.0.0.1:5015`, and runs the recorder. It does not care where the targets come from.

| Flag | Meaning |
|---|---|
| `--no-start-bridge` | Do **not** start Seeed's leader-arm reader. The Quest bridge (Terminal 2) sends the targets instead. Without this flag, Isaac Sim would try to open the leader arm. |
| `--single-viewport`, `--realtime-renderer` | Lighter rendering for 8 GB laptop GPUs (same as the Seeed guide) |
| `--no-recording` | Turns off the S/C recording keys, because this is only a test. Section 9 leaves it out. |

**[PC]** Wait until the scene is loaded. Until the bridge starts, the terminal may print `[watchdog] Leader data timed out`; that is expected.

**[PC]** Maximise the Isaac Sim window (double-click its title bar). Then set the view, which makes VR control intuitive later. Click **Perspective** at the top of the viewport. Orbit with **Alt + left drag** until you look from **behind the robot** toward the vials, with the robot base near the bottom of the screen. Your hand's "forward" will then be "up the screen". Use the mouse only: some keys control the task (Seeed guide, Appendix A).

### 4.2 Terminal 2 — run the axis test

**[PC]** Open a second PowerShell window (Terminal 2) and run:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101_quest.bat --mock axis
```

Expected first lines:

```text
[quest] Settings: ...\config\quest_config_so101.json
[quest-ik] Kinematics: usd (so101_vials_sorting.usda)
[quest] MOCK 'axis': no headset needed; the web server is not started
[quest] Sending to udp://127.0.0.1:5015 at 60 Hz
[axis-test] Phase 1/6: hand FORWARD 6 cm -> EXPECT: gripper moves AWAY from the robot base
[quest] Clutch ON  (anchor TCP [...] m, view yaw -0 deg)
```

If the kinematics line says `urdf (built-in so101_new_calib table)`, `usd-core` or the LFS asset is missing. The bridge still works, but watch the axis test closely.

**[PC]** Arrange the two windows so you can see the Isaac Sim viewport and Terminal 2 together. Each phase moves for 1.5 s, holds 1 s, and returns in 1.5 s. The bridge pretends to be a hand; nobody touches anything. Watch the arm:

| Phase | Simulated hand | The arm should |
|---|---|---|
| 1 | forward 6 cm | move the gripper **away from the robot base** |
| 2 | right 6 cm | move to the **robot's right**, seen from behind the robot |
| 3 | up 6 cm | move **up** |
| 4 | tilt up 25° | tip the **tool up** (wrist pitch), the gripper tip staying in place |
| 5 | roll clockwise 40° | **roll the gripper clockwise**, seen from behind |
| 6 | squeeze trigger | **close the jaw**, then open it |

Phase 1 may stop a little short of 6 cm, because the arm reaches the edge of its workspace (`reach_max_m`). That is the safety clamp working.

**[PC]** When `[axis-test] Done` appears, click Terminal 2 and press **Ctrl+C**. Leave Isaac Sim running for Section 6.

### 4.3 Fix a wrong direction

**[PC]** Edit `config\quest_config_so101.json` in Notepad, save, and rerun 4.2. `xr_to_robot` is a 3×3 matrix: its rows are the robot's world X, Y and Z; its columns are the hand's right, up and back directions.

| Symptom | Change in `quest_config_so101.json` |
|---|---|
| Phase 1 moves toward the base | `xr_to_robot` row 2: `[0.0, 0.0, 1.0]` → `[0.0, 0.0, -1.0]` |
| Phase 2 goes to the robot's left | `xr_to_robot` row 1: `[-1.0, 0.0, 0.0]` → `[1.0, 0.0, 0.0]` |
| Phase 3 goes down | `xr_to_robot` row 3: `[0.0, 1.0, 0.0]` → `[0.0, -1.0, 0.0]` |
| Phase 1 goes sideways (forward and right are swapped) | Replace `xr_to_robot` with `[[0,0,-1],[-1,0,0],[0,1,0]]`; if phase 1 is still sideways, try `[[0,0,1],[1,0,0],[0,1,0]]`. Installing `usd-core` usually prevents this. |
| Phase 4 tips the tool down | `"pitch_sign": -1.0` |
| Phase 5 rolls anticlockwise | `"roll_sign": -1.0` |
| Phase 6 opens instead of closing | swap the values of `jaw_open_deg` and `jaw_closed_deg` |

## 5. Open the firewall and find the PC's IP address

**Why:** the Quest connects to the PC on TCP port 8443. Windows blocks incoming connections unless they are allowed.

1. **[HANDS]** Plug the laptop into its charger. **[PC]** Connect it to the lab router's Wi-Fi (or with an Ethernet cable to the same router).
2. **[PC]** Make the Wi-Fi a **private** network: **Settings → Network & internet → Wi-Fi → (your network) → Network profile type → Private network**.
3. **[PC]** Allow port 8443 on private networks. Right-click **Start → Terminal (Admin)** (or Windows PowerShell (Admin)), accept the permission prompt, and run once:

```powershell
New-NetFirewallRule -DisplayName "SO101 Quest bridge 8443" -Direction Inbound -Protocol TCP -LocalPort 8443 -Action Allow -Profile Private
```

If Windows Security later asks whether Python may use the network, tick **Private networks** and click **Allow**.

4. **[PC]** Find the PC's Wi-Fi IP address (normal PowerShell):

```powershell
(Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias "Wi-Fi").IPAddress
```

**[HANDS]** Write it on a sticky note on the monitor, for example `192.168.1.23`; the operator will type it in the headset. The bridge also prints its addresses when it starts. If several are listed, use the one for the Wi-Fi adapter.

## 6. Test the Wi-Fi path on the PC (still no headset)

This adds the HTTPS server, certificate and WebSocket to the test, using a fake Quest.

**[PC]** In Terminal 2, start the bridge for real (no `--mock`):

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101_quest.bat
```

Expected:

```text
[quest] Made a self-signed certificate in ...\rebot-arm-dli-isaacsim\quest_cert
[quest] Open ONE of these in the Quest Browser (same Wi-Fi as this PC):
          https://192.168.1.23:8443/
        Desktop test on this PC: https://localhost:8443/
[quest] headset=no rx=0/s clutch=off tcp=[...] ...
```

**[PC]** Open a third PowerShell window (Terminal 3) and send the axis test over the WebSocket:

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
cd $HOME\rebot-arm-dli-isaacsim
python scripts\quest_ws_probe.py
```

Expected: Terminal 2 prints `[quest] Headset connected from 127.0.0.1`, then `headset=yes rx=72/s`, then `Clutch ON`. The simulated arm repeats the six phases from Section 4. Close Terminal 3 when the probe prints `Done`.

**[PC] Optional page check:** open `https://localhost:8443/` in Chrome or Edge on the PC. Click **Advanced → Continue to localhost (unsafe)**. The page should show `bridge connected | no immersive mode reported`, with grey Start buttons. That is normal on a desktop browser, and it proves the page and the WebSocket work.

## 7. Prepare the Meta Quest 3

### 7.1 Once per headset (lecturer, before the course)

1. **[HANDS]** Charge the headset with its USB-C cable and power adapter.
2. **[HANDS]** New controllers: pull the paper battery tab out of each one. Otherwise, check each has an AA battery.
3. **[HANDS]** Turn on the headset: **hold the power button** until the Meta logo appears. Turn on the controllers: **hold the Meta button** (right) and the **Menu button** (left) until each one vibrates.
4. **[HEADSET]** First-time setup: follow the on-screen steps with the Meta Horizon phone app and the lab's Meta account.
5. **[HEADSET]** Wi-Fi: press the **Meta button** to open the menu, open **Settings → Wi-Fi**, choose the lab router and enter its password. Select with the controller ray and the trigger.
6. **[HEADSET]** Update: **Settings → General → Software update**, install any update, then restart. Older software may fail to connect.

Menu names change between Quest software versions; look for the closest match.

### 7.2 Before each session (operator, helped by the partner)

1. **[HANDS]** Unplug the headset from the charger. Put on both controller **wrist straps** and pull the slider tight.
2. **[HANDS]** Glasses wearers: before putting the headset on, press the **eye-relief button** beside one lens, slide the facial interface outward, and repeat on the other side.
3. **[HANDS]** Fit the headset:
    1. Loosen the side straps.
    2. Hold the front against your face with one hand, and pull the strap over the back of your head with the other.
    3. Tighten the side straps until the headset is snug. Adjust the top strap so the weight sits on your head, not your cheeks.
    4. Turn the **lens spacing wheel** (underneath, bottom left) until text looks sharp.
4. **[HANDS]** If the screen is dark, tap the **power button** to wake the headset. Press any controller button to wake the controllers.
5. **[HANDS]** Stand on your operating spot, facing the monitor.
6. **[HEADSET]** If the Quest asks for a boundary, choose **Stationary**. (Otherwise set it from the Meta button menu: **Quick settings → Boundary → Stationary**; some versions call it Quick controls.)
7. **[HANDS]** Reset the view: point the right controller straight ahead at the monitor, then **press and hold the Meta button** until the view resets.

## 8. Connect the Quest and teleoperate

### 8.1 Start the PC side (partner)

1. **[PARTNER] [PC]** Terminal 1: start Isaac Sim exactly as in Section 4.1. Wait for the scene, maximise the window, and set the view from behind the robot.
2. **[PARTNER] [PC]** Terminal 2: start the bridge with `.\run_so101_quest.bat`, as in Section 6. Leave Terminal 3 closed.
3. **[PARTNER]** Read the address the bridge printed (for example `https://192.168.1.23:8443/`) to the operator, or point to the sticky note.

### 8.2 Open the page in the headset (operator)

1. **[HANDS]** Stand on your operating spot, facing the monitor, with both wrist straps on.
2. **[HEADSET]** Press the **Meta button** to open the menu. Open the **App library** (grid icon) and start **Browser**.
3. **[HEADSET]** Point at the address bar and pull the trigger: a keyboard appears. Type the address, for example `https://192.168.1.23:8443/`, by pointing at each key and pulling the trigger. Then select **Enter**.
4. **[HEADSET]** The browser warns **"Your connection is not private"**. Select **Advanced**, then **Proceed to 192.168.1.23 (unsafe)**. This is expected: the bridge made its own certificate. The headset remembers it until the PC's IP address changes.
5. **[HEADSET]** The page shows `bridge connected | WebXR ready`. Add a bookmark from the browser menu, so next time you skip the typing.
6. **[PARTNER] [PC]** Check that Terminal 2 printed `[quest] Headset connected from 192.168.x.x`.
7. **[HEADSET]** Point at **Start (passthrough)** and pull the trigger. If the Quest asks to allow the immersive session, select **Allow**. The page disappears and you see your room, with the monitor in front of you.
8. **[PARTNER] [PC]** Check that Terminal 2 now shows `headset=yes rx=72/s` (about 72; it depends on the headset's refresh rate).

### 8.3 First movements (operator moves, partner watches)

1. **[HANDS]** Look at the monitor. Hold the right controller in the **rest position**: elbow bent, hand in front of your chest.
2. **[HANDS]** **Squeeze and hold the grip** with your middle finger. The controller buzzes once. **[PARTNER]** Terminal 2 prints `Clutch ON`.
3. **[HANDS]** Keep holding the grip and move your hand **slowly about 10 cm forward**: the simulated gripper moves away from the robot base. Try left, right, up and down the same way.
4. **[HANDS]** **Release the grip**: the arm freezes (`Clutch OFF`). Bring your hand back to the rest position, squeeze again and continue. This "ratchet" is how you make long moves.
5. **[HANDS]** **Pull the trigger** with your index finger: the gripper closes. Release it: the gripper opens.
6. **[HANDS]** While holding the grip, **tilt the front of the controller** up or down to tip the tool. **Roll your forearm** to turn the wrist.
7. **[PARTNER]** Call out what you see on the monitor until the operator is confident.

| Physical action | What the robot does |
|---|---|
| Hold the **grip** (middle finger) | The arm follows your hand. Release it to freeze the arm and reposition your hand. |
| Pull the **trigger** (index finger) | Closes the gripper. A half pull gives a half-closed jaw. |
| Tilt the front of the controller up or down | Tool pitch, measured from where your hand was when you squeezed |
| Roll your forearm | Wrist roll |
| Where you look when you squeeze | Becomes "forward" for that squeeze, so look at the monitor when you squeeze |

Tips for the operator:

- Move about half as fast as feels natural. The simulator also smooths the motion, so fast moves lag.
- Keep the controller in front of you, where the headset cameras can see it. Behind your back or tight against your body, tracking is lost.
- Approach from above, open the gripper fully, lower, then pull the trigger.
- If the arm stops following although you hold the grip, it is at the edge of its reach. Move your hand back toward you.

### 8.4 Pause, leave and come back

| Situation | Operator does | Result |
|---|---|---|
| Short pause | **[HANDS]** Release the grip | The arm holds its pose |
| Leave the session | **[HANDS]** Press the **Meta button**; **[HEADSET]** exit the session from the menu | The bridge gets no data for 0.5 s, releases the clutch, and the arm holds. Isaac Sim keeps running. |
| Take the headset off | **[HANDS]** Hold the front, lift the strap off the back of your head | The headset goes to sleep; same result as leaving |
| Come back | **[HANDS]** Put the headset on, tap the power button if dark; **[HEADSET]** in the browser tab, select **Start (passthrough)** again | Clutch is off until you squeeze the grip |
| "Forward" feels wrong | **[HANDS]** Face the monitor, point the controller straight ahead, **press and hold the Meta button** | The view resets; look at the monitor when you squeeze |

## 9. Record demonstrations

Recording uses Seeed's recorder unchanged. **S** starts and stops an episode, **C** cancels it, **R** resets and randomises the vials. Isaac Sim reads these keys only when its viewport has keyboard focus.

### 9.1 Start the PC side for recording (partner)

**[PARTNER] [PC]** If Isaac Sim is still running from Section 8, close its window first. In Terminal 1, start it again with recording on, into its own dataset:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101.bat --no-start-bridge --single-viewport --realtime-renderer `
  --dataset-root datasets\so101_vials_quest `
  --repo-id local/so101_vials_quest `
  --task-name "Put the three vials into the vial rack"
```

**[PARTNER] [PC]** In Terminal 2, stop any bridge still running (**Ctrl+C**), then start it again. Choose one way to press S, C and R:

| Way | Terminal 2 | Who presses the keys |
|---|---|---|
| A. Partner on the keyboard (recommended first) | `.\run_so101_quest.bat` | The partner, on the PC keyboard |
| B. Quest buttons (untested on Windows) | `.\run_so101_quest.bat --quest-keys` | The operator: **A** = S, **B** = C, **X** (left controller) = R |

**[PARTNER] [PC]** In both ways, **click once inside the Isaac Sim viewport** after Terminal 2 is running, so Isaac Sim has keyboard focus. Then do not click on other windows during recording.

With way B, Terminal 2 prints `pressed S in 'Isaac Sim ...'`. If another window is in front, it prints `NOT sent` instead, and no key reaches the wrong window. If your Isaac Sim window title does not contain "Isaac Sim", change `key_window_title` in the config.

**[HEADSET]** The operator opens the bookmarked page (or keeps it open: it reconnects to the bridge by itself) and selects **Start (passthrough)**, as in Section 8.2, steps 5–8.

### 9.2 One episode: who does what

| Step | Operator ([HANDS] / [HEADSET]) | Partner ([PC]) | Terminal 1 shows |
|---|---|---|---|
| 1. Reset | Release the grip, hand at rest. (Way B: press **X**.) | Press **R** | `[RESET] seed=...`; the vials move to new places |
| 2. Get ready | Squeeze, bring the gripper above the table, release. Trigger released (gripper open). | Check the gripper is in view on the monitor | — |
| 3. Start | Say "ready". (Way B: press **A**.) | Press **S** | `[record] Episode started at 30 FPS -> ...` |
| 4. Do the task | Grip and move; pull the trigger to grasp a vial; place it in the rack; release the trigger to open. Repeat for all three vials. | Watch the monitor; call out problems | Status lines once per second |
| 5. Finish | Open the gripper fully, release the grip, hold still. (Way B: press **A**.) | Press **S** | `[record] Episode queued: ... frames`, then `[dataset] Episode saved; total completed: N` |
| Bad attempt | Say "cancel". (Way B: press **B**.) | Press **C** instead of S | `[record] Current episode canceled; no dataset data was written` |

Swap roles every few episodes. Seeed's recorder refuses to start an episode when no packets arrive. The bridge sends at 60 Hz all the time, even while the clutch is released, so this does not happen.

### 9.3 Check the data

**[PC]** Use the Seeed guide's tools: `check_frames.py` (step 8.1) and `lerobot-dataset-viz` (Section 7), with `datasets\so101_vials_quest`. Train exactly as in the Seeed guide Section 9, with `--dataset.repo_id=local/so101_vials_quest`.

**What the dataset contains:** the same features as leader-arm data. `action` is the commanded joints, written in the leader-value units Seeed's keyboard mode uses. `observation.state` is the simulated joints. The images come from the `front` and `external` cameras. Before merging Quest data with real-arm data, read the units note in the Seeed guide, step 13.6.

### 9.4 End of session

1. **[HANDS]** Operator: release the grip, press the **Meta button** and exit the session. Take the headset off by holding the front and lifting the strap off the back of your head.
2. **[PARTNER] [PC]** Click Terminal 2 and press **Ctrl+C** to stop the bridge.
3. **[PARTNER] [PC]** Close the Isaac Sim window. Wait until Terminal 1 has finished `[dataset] Waiting for background episode writes to finish...` and returned to the prompt, so the last episode is saved.
4. **[HANDS]** Wipe the facial interface and controllers (alcohol-free wipe); clean the lenses with a dry microfibre cloth only.
5. **[HANDS]** Put the headset on charge, out of direct sunlight. Take the wrist straps off.
6. **[PC]** Note how many episodes were saved (the last `total completed` number).

## 10. Tune the feel

All settings are in `config\quest_config_so101.json`. Restart the bridge after editing.

| Setting | Default | Effect |
|---|---|---|
| `scale` | 1.0 | Metres of gripper motion per metre of hand motion. Try 0.6 for fine work. |
| `target_smoothing` | 0.5 | 0–1. Lower values are smoother but lag more. |
| `max_joint_step_deg` | 4.0 | Largest joint change per packet (4° × 60 Hz = 240°/s, the joints' speed limit) |
| `clutch_threshold` | 0.5 | How hard you must squeeze the grip to engage |
| `follow_pitch`, `follow_roll` | true | Set false to keep the tool angle fixed and move position only (easier for beginners) |
| `pitch_limits_deg` | [-89, 60] | Allowed tool pitch (-90 = pointing straight down) |
| `tcp_z_min_m` | 0.0 | Lowest tool point height, a floor so the gripper cannot dive through the table |
| `reach_max_m` | 0.30 | Furthest the tool point may be from the shoulder |
| `jaw_open_deg`, `jaw_closed_deg` | 70, 0 | Jaw angle with the trigger released and fully pulled |
| `align_to_head_yaw` | true | "Forward" = where you look when you grip. Set false to use the direction you faced when the session started. |
| `home_leader_raw` | Seeed's mock "hold" pose | Pose sent before the first grip |
| `https_port` | 8443 | Page port (also change the firewall rule) |
| `buttons_to_keys`, `key_window_title` | A→S, B→C, left X→R; "Isaac Sim" | For `--quest-keys` |

## 11. Develop: how the bridge works

This section is for lecturers and learners who will read or extend the code (Appendix A).

### 11.1 Code map

| File | Main parts |
|---|---|
| `quest_web\index.html` | `start()` opens a WebXR session (`immersive-ar` = passthrough). `onFrame()` runs every display frame: it reads `inputSources` (grip pose, `gamepad.buttons`) and the viewer pose, then sends one JSON message over the WebSocket. `connect()` reconnects every second if the bridge restarts. |
| `so101_quest_bridge.py` | `run_web_server()` (aiohttp HTTPS + `/ws`), `ensure_certificate()`, `SharedInput` (latest frame, thread-safe), `QuestTeleop.update()` (one control tick), `control_loop()` (60 Hz thread that sends UDP), `MockQuest` (scripted frames), `KeySender` (optional S/C/R presses) |
| `so101_quest_kinematics.py` | `KinematicsModel.fk()` (same chain as `so101_teleop.py::_fk`), `tcp()`, `solve()` (IK), `usd_model()` (reads the frames from the scene, like `_build_kinematics`), `urdf_model()` (built-in fallback) |

The web server runs in the main thread (asyncio). The control loop runs in its own thread with `time.sleep`, because Python's sleep is more precise than asyncio's timer on Windows.

### 11.2 One control tick (60 times a second)

1. **Read input.** Take the newest controller frame. If none arrived for 0.5 s, treat the controller as gone.
2. **Clutch.** When the grip crosses the threshold, store the anchors: hand position `p0`, gripper point `x0`, tool pitch `φ0`, wrist roll `q5_0`, the hand's pitch `θ0` and roll `ρ0`, and the head's yaw `ψ`.
3. **Target.** While gripping:

```text
x_target = x0 + scale · M · Ry(-ψ) · (p_hand - p0)        position
φ_target = φ0 + pitch_sign · (θ_hand - θ0)                tool pitch
q5       = q5_0 + roll_sign · wrap(ρ_hand - ρ0)           wrist roll (set directly)
```

`Ry(-ψ)` turns the hand motion into "the direction I was looking when I gripped". `M` (`xr_to_robot`) maps WebXR axes (x right, y up, -z forward) to Seeed's world (forward = -Y, robot's right = -X, up = +Z).

4. **Workspace clamp.** The target is kept above `tcp_z_min_m` and within `reach_max_m` of the shoulder, then smoothed.
5. **IK** (damped least squares). It solves four joints (Rotation, Pitch, Elbow, Wrist_Pitch) for a 4-number task: x, y, z and the weighted pitch. It runs up to 12 iterations, starting from the current pose:

```text
e  = [ x_target - x(q) ,  w · (φ_target - φ(q)) ]      w = 0.05 m per rad
J  = ∂e/∂q   (numerical, 4 × 4)
Δq = (JᵀJ + λ²I)⁻¹ Jᵀ e                                λ = 0.02
```

The SO-101 has only 5 joints, so it cannot copy every hand rotation. This split (IK for position and pitch, direct wrist roll) is the same idea as Seeed's keyboard IK mode.

6. **Anti-windup.** If the target is out of reach (IK error > 2 cm), the anchor moves so the target sits on the arm again. This way the arm responds immediately when you move back.
7. **Gripper.** The trigger (0–1) blends `jaw_open_deg` → `jaw_closed_deg`.
8. **Safety, then send.** Each joint is clamped to ±`max_joint_step_deg` per tick and to Seeed's joint limits. Then one packet goes out. The packet uses exactly Seeed's format:

```json
{"sequence": 1520, "timestamp": 1764590000.1,
 "joint_positions": [0.0, -0.436, 0.327, 0.415, 0.0, 1.222],
 "gripper_position": 0.727,
 "leader_positions": [0.0, -25.0, 25.0, 25.0, 0.0, 72.7],
 "source": "so101_quest"}
```

`joint_positions` are sim radians (5 arm + Jaw). `leader_positions` go into the dataset as the action.

### 11.3 Extension exercises

1. **Fine mode:** while the left grip is held, use `scale` = 0.3. (`QuestTeleop.update`, read `frame["left"]["buttons"][1]`.)
2. **Reach warning:** send `ik_err` back over the WebSocket, and pulse the controller in `index.html` when it is above 1 cm.
3. **Hand tracking:** request the WebXR `hand-tracking` feature and use the thumb–index pinch distance as the trigger.
4. **Log raw VR data:** save each received frame with a timestamp to a `.jsonl` file, then compare hand paths between learners.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `ModuleNotFoundError: aiohttp` (or `cryptography`, `pxr`) | Redo Section 2 with the LeRobot venv active |
| `ModuleNotFoundError: so101_protocol` | The kit was extracted to the wrong folder. `so101_quest_bridge.py` must be in `rebot-arm-dli-isaacsim\scripts` |
| `[error] LeRobot Python was not found` | Keep `rebot_lerobot` next to `rebot-arm-dli-isaacsim`, or set `$env:LEROBOT_PYTHON = "<path>\python.exe"` |
| `[quest-error] Cannot open port 8443` | Another bridge is still running: close it, or use `--https-port 8444` (and allow 8444 in the firewall) |
| Kinematics line says `urdf` | Install `usd-core` (Section 2) and run `git lfs pull` (Seeed Section 3); otherwise rely on the axis test |
| Quest: "This site can't be reached" | Wrong IP, different Wi-Fi, firewall rule missing, or Wi-Fi set to Public (Section 5) |
| Page: `bridge not connected (retrying)` | Bridge not running, or the certificate was remade after an IP change. Reload the page and accept the warning again. |
| Page: Start buttons stay grey | The page was not opened over `https://`, or not in the Quest Browser |
| `headset=yes` but `rx=0/s` | The page is open but you have not pressed Start yet |
| Arm does not move although you grip | Clutch threshold too high (lower `clutch_threshold`), or the arm is at the edge of its reach (move back) |
| Arm moves the wrong way | Run the axis test (Section 4) and use the table in 4.3. Look at the monitor when you squeeze the grip. |
| Motion lags or jerks | Weak Wi-Fi, or Isaac Sim is slow: keep `--single-viewport --realtime-renderer`; raise `target_smoothing` toward 0.8 |
| `[record-warn] The leader is offline` | The bridge is not running, or it sends to a different port. Check `udp` in `teleop_config_so101.json` |
| `--quest-keys` prints `NOT sent` | Click inside the Isaac Sim viewport. Check that `key_window_title` matches the window title. |
| `--quest-keys` says pressed, but Isaac Sim ignores it | Isaac Sim may not accept synthetic key presses; use way A (second learner) |
| `[watchdog] Leader data timed out` in Terminal 1 | Normal while the bridge is stopped. If it happens while the bridge runs, the sim is too slow (Seeed troubleshooting) |

**Hardware problems**

| Symptom | Fix |
|---|---|
| No pointer ray, or the controller is not tracked | Press any button to wake it; check its AA battery; keep it in front of the headset; make the room brighter |
| The arm jumps or shakes while your hand is still | Tracking is poor: clean the front cameras, avoid strong sunlight and dark rooms, keep the controller in view |
| Picture is blurry | Turn the lens spacing wheel; adjust the strap and the headset angle; clean the lenses with a dry microfibre cloth |
| Hard to read the monitor through passthrough | Maximise the Isaac Sim window; stand closer; use a larger monitor |
| "Forward" drifts or the view is turned | Face the monitor, point the controller ahead and press and hold the Meta button (reset view) |
| Headset went dark during a session | It slept because it moved off the face: tap the power button, put it on properly, select **Start (passthrough)** again |
| Grip pressed but no buzz and no `Clutch ON` | The session is not running (press **Start (passthrough)**), or squeeze harder (or lower `clutch_threshold`) |
| Low battery warning | Charge the headset between sessions; replace the controller's AA battery |

## Notes and sources

**Intentional omissions**

- **No immersive view of the simulation in the headset.** The learner sees the monitor through passthrough. Streaming Isaac Sim into the headset needs CloudXR (Linux) or Quest Link plus Isaac Sim's XR mode; neither is covered.
- **Hand tracking, left-arm control and a bimanual setup** are left as exercises (11.3).
- **No changes to Seeed's files.** The recording keys therefore stay keyboard keys; `--quest-keys` presses them for you.
- **The built-in kinematics table** is from TheRobotStudio's `so101_new_calib.urdf`. The USD asset could not be downloaded here (Git LFS), so the built-in table's base yaw (-90°) is inferred from Seeed's keyboard directions. With `usd-core` and the LFS asset, the bridge reads the exact frames instead.
- **Real-arm VR teleoperation** (driving the physical follower from the Quest) is not covered. The same bridge could feed LeRobot's follower, but that needs extra safety work.
- **First-time headset setup** (Meta account, Meta Horizon phone app, pairing) is only outlined in 7.1; follow Meta's own setup guide.
- **Quest menu names** follow Meta's help pages at the time of writing and change between software versions.
- **Not yet run on Windows or with a real Quest 3 and Isaac Sim** (see the testing note in the Overview).

**Sources**

- [Seeed-Projects/rebot-arm-dli-isaacsim](https://github.com/Seeed-Projects/rebot-arm-dli-isaacsim): `so101_protocol.py` (packet format and joint ranges), `so101_leader_bridge.py` (bridge pattern), `so101_teleop.py` (FK chain, keyboard IK, keys, watchdog)
- [TheRobotStudio SO-ARM100: SO101 `so101_new_calib.urdf`](https://github.com/TheRobotStudio/SO-ARM100) (built-in joint origins)
- [MDN: WebXR inputs and the `xr-standard` gamepad mapping](https://developer.mozilla.org/en-US/docs/Web/API/WebXR_Device_API/Inputs)
- [Meta IWER (Immersive Web Emulation Runtime)](https://github.com/meta-quest/immersive-web-emulation-runtime), used to emulate a Quest 3 in testing
- [LeRobot: Isaac Teleop with SO-101](https://huggingface.co/docs/lerobot/en/isaac_teleop) (clutch design reference)
- [Meta: How to set up your Meta Quest 3](https://www.meta.com/help/quest/10004693912934783/) (turning on controllers, fit, eye-relief buttons, wrist straps)
- [Meta: Reset your view](https://www.meta.com/help/quest/149215193811647/) (press and hold the Meta button)
- [telegrip](https://github.com/DipFlip/telegrip) and [XLeVR](https://xlerobot.readthedocs.io/en/latest/simulation/getting_started/vr_sim.html) (WebXR-to-Python design references)

## Appendix A. Full source listings

These are the six files in `so101_quest_kit.zip`. To create one by hand, copy it into Notepad and save it with **Encoding: UTF-8** under the path shown.

### A.1 `run_so101_quest.bat` (project folder)

```bat
@echo off
setlocal
rem Start the Meta Quest bridge with the LeRobot venv Python (no activation needed).
rem Usage: run_so101_quest.bat [--mock axis] [--quest-keys] [other bridge flags]
if not defined LEROBOT_PYTHON set "LEROBOT_PYTHON=%~dp0..\rebot_lerobot\.venv\Scripts\python.exe"
if not exist "%LEROBOT_PYTHON%" (
  echo [error] LeRobot Python was not found: %LEROBOT_PYTHON%
  echo [hint] Set LEROBOT_PYTHON to your rebot_lerobot\.venv\Scripts\python.exe
  exit /b 1
)
set "PYTHONUNBUFFERED=1"
cd /d "%~dp0"
"%LEROBOT_PYTHON%" "%~dp0scripts\so101_quest_bridge.py" %*
exit /b %ERRORLEVEL%
```

### A.2 `config\quest_config_so101.json`

```json
{
  "https_port": 8443,
  "scale": 1.0,
  "xr_to_robot": [
    [-1.0, 0.0, 0.0],
    [0.0, 0.0, 1.0],
    [0.0, 1.0, 0.0]
  ],
  "align_to_head_yaw": true,
  "clutch_threshold": 0.5,
  "follow_pitch": true,
  "follow_roll": true,
  "pitch_sign": 1.0,
  "roll_sign": 1.0,
  "pitch_limits_deg": [-89.0, 60.0],
  "tcp_z_min_m": 0.0,
  "reach_max_m": 0.3,
  "target_smoothing": 0.5,
  "max_joint_step_deg": 4.0,
  "ik_iterations": 12,
  "jaw_open_deg": 70.0,
  "jaw_closed_deg": 0.0,
  "home_leader_raw": {
    "shoulder_pan.pos": 0.0,
    "shoulder_lift.pos": -25.0,
    "elbow_flex.pos": 25.0,
    "wrist_flex.pos": 25.0,
    "wrist_roll.pos": 0.0,
    "gripper.pos": 70.0
  },
  "stale_timeout_s": 0.5,
  "buttons_to_keys": {
    "right_a": "S",
    "right_b": "C",
    "left_x": "R"
  },
  "key_window_title": "Isaac Sim"
}
```

### A.3 `scripts\so101_quest_bridge.py`

```python
#!/usr/bin/env python3
"""Meta Quest 3 -> Seeed SO-101 Isaac Sim bridge (the "VR bridge").

It takes the place of ``so101_leader_bridge.py``: instead of reading a
leader arm over USB, it reads the Quest 3 right controller over Wi-Fi and
sends exactly the same UDP packets (``so101_protocol.py``) to
``so101_teleop.py``.  The Isaac Sim app, the recorder and the dataset writer
are not changed.

    Quest Browser (WebXR page)  --wss://<pc-ip>:8443/ws-->  this bridge
        clutch -> target pose -> IK -> safety -> UDP 127.0.0.1:5015 (60 Hz)

Controls (right controller):
    grip (middle finger)   hold = the arm follows your hand (clutch)
    trigger (index finger) close the gripper (analog)
    tilt / roll the hand   tool pitch / wrist roll
    A / B, left X          optional: send S / C / R to Isaac Sim (--quest-keys)

Run inside the LeRobot venv, from the project folder:
    python scripts/so101_quest_bridge.py              # real Quest
    python scripts/so101_quest_bridge.py --mock axis  # no headset: direction test
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import datetime
import ipaddress
import json
import math
import socket
import ssl
import sys
import threading
import time
from pathlib import Path

import numpy as np

from so101_protocol import (
    SO101_JOINT_RANGES_DEG,
    SO101_LEADER_JOINTS,
    encode_payload,
    jaw_openness,
    rad_to_raw,
    raw_to_rad,
)
from so101_quest_kinematics import KinematicsModel, load_model


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TELEOP_CONFIG = PROJECT_ROOT / "config" / "teleop_config_so101.json"
QUEST_CONFIG = PROJECT_ROOT / "config" / "quest_config_so101.json"
SCENE_FILE = PROJECT_ROOT / "scenes" / "so101_vials_sorting.usda"
WEB_DIR = Path(__file__).resolve().parent / "quest_web"
CERT_DIR = PROJECT_ROOT / "quest_cert"

DEFAULTS = {
    "https_port": 8443,
    "scale": 1.0,
    "xr_to_robot": [[-1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]],
    "align_to_head_yaw": True,
    "clutch_threshold": 0.5,
    "follow_pitch": True,
    "follow_roll": True,
    "pitch_sign": 1.0,
    "roll_sign": 1.0,
    "pitch_limits_deg": [-89.0, 60.0],
    "tcp_z_min_m": 0.0,
    "reach_max_m": 0.30,
    "target_smoothing": 0.5,
    "max_joint_step_deg": 4.0,
    "ik_iterations": 12,
    "jaw_open_deg": 70.0,
    "jaw_closed_deg": 0.0,
    "home_leader_raw": {
        "shoulder_pan.pos": 0.0,
        "shoulder_lift.pos": -25.0,
        "elbow_flex.pos": 25.0,
        "wrist_flex.pos": 25.0,
        "wrist_roll.pos": 0.0,
        "gripper.pos": 70.0,
    },
    "stale_timeout_s": 0.5,
    "buttons_to_keys": {"right_a": "S", "right_b": "C", "left_x": "R"},
    "key_window_title": "Isaac Sim",
}

# xr-standard gamepad layout of the Quest Touch controllers
BTN_TRIGGER, BTN_GRIP, BTN_STICK, BTN_A_X, BTN_B_Y = 0, 1, 3, 4, 5


# ============================================================== small helpers

def _quat_xyzw_to_matrix(q) -> np.ndarray:
    x, y, z, w = (float(v) for v in q)
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def _wrap(angle: float) -> float:
    return (angle + math.pi) % (2 * math.pi) - math.pi


def _rot_y(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def controller_pitch_roll(q_xyzw, last_roll: float = 0.0) -> tuple[float, float]:
    """Pitch (up = +) of the pointing direction, and roll about it (clockwise = +).

    WebXR grip space: -Z points forward along the hand, +Y is up.
    """
    rot = _quat_xyzw_to_matrix(q_xyzw)
    forward = rot @ np.array([0.0, 0.0, -1.0])
    up_ctrl = rot @ np.array([0.0, 1.0, 0.0])
    pitch = math.asin(max(-1.0, min(1.0, forward[1])))
    right_ref = np.cross(forward, np.array([0.0, 1.0, 0.0]))
    norm = np.linalg.norm(right_ref)
    if norm < 0.15:  # pointing almost straight up/down: roll is undefined
        return pitch, last_roll
    right_ref /= norm
    up_ref = np.cross(right_ref, forward)
    roll = math.atan2(float(up_ctrl @ right_ref), float(up_ctrl @ up_ref))
    return pitch, roll


def head_yaw(q_xyzw) -> float:
    """Yaw of the headset's view direction (0 = facing the XR -Z axis)."""
    forward = _quat_xyzw_to_matrix(q_xyzw) @ np.array([0.0, 0.0, -1.0])
    return math.atan2(-forward[0], -forward[2])


def load_settings(path: Path | None) -> dict:
    settings = copy.deepcopy(DEFAULTS)
    if path is not None and path.exists():
        user = json.loads(path.read_text(encoding="utf-8-sig"))
        settings.update(user)
        print(f"[quest] Settings: {path}")
    else:
        print("[quest] Settings: built-in defaults (no config/quest_config_so101.json)")
    return settings


# =============================================================== shared state

class SharedInput:
    """Latest controller frame, written by the web server, read by the loop."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._frame: dict | None = None
        self._stamp = 0.0
        self.clients = 0
        self.frames_received = 0

    def put(self, frame: dict) -> None:
        with self._lock:
            self._frame = frame
            self._stamp = time.monotonic()
            self.frames_received += 1

    def get(self) -> tuple[dict | None, float]:
        with self._lock:
            age = time.monotonic() - self._stamp if self._frame else float("inf")
            return self._frame, age


# ============================================================ optional keys

class KeySender:
    """Press S / C / R in the Isaac Sim window from the Quest buttons (Windows).

    Seeed's recorder reads these keys from the focused Isaac Sim window, so
    the bridge sends a real key press only when that window is in front.
    """

    VK = {"S": 0x53, "C": 0x43, "R": 0x52}

    def __init__(self, enabled: bool, title_part: str) -> None:
        self.enabled = enabled
        self.title_part = title_part.lower()
        self._user32 = None
        if enabled and sys.platform == "win32":
            import ctypes
            self._user32 = ctypes.windll.user32
            self._ctypes = ctypes
        elif enabled:
            print("[quest-keys] Key sending needs Windows; button presses will only be printed")

    def _foreground_title(self) -> str:
        hwnd = self._user32.GetForegroundWindow()
        buf = self._ctypes.create_unicode_buffer(512)
        self._user32.GetWindowTextW(hwnd, buf, 512)
        return buf.value

    def press(self, key: str, reason: str) -> None:
        if not self.enabled:
            return
        if self._user32 is None:
            print(f"[quest-keys] {reason}: would press {key}")
            return
        title = self._foreground_title()
        if self.title_part not in title.lower():
            print(f"[quest-keys] {reason}: NOT sent - the window in front is '{title}'. "
                  "Click the Isaac Sim viewport once, then try again.")
            return
        vk = self.VK[key]
        scan = self._user32.MapVirtualKeyW(vk, 0)
        self._user32.keybd_event(vk, scan, 0, 0)
        time.sleep(0.03)
        self._user32.keybd_event(vk, scan, 2, 0)  # KEYEVENTF_KEYUP
        print(f"[quest-keys] {reason}: pressed {key} in '{title}'")


# ========================================================= teleop controller

class QuestTeleop:
    """Clutch + target pose + IK + safety. Produces the 6 sim joint targets."""

    def __init__(self, model: KinematicsModel, settings: dict) -> None:
        self.model = model
        self.s = settings
        ranges = [SO101_JOINT_RANGES_DEG[j] for j in SO101_LEADER_JOINTS]
        self.lower = np.radians([r[0] for r in ranges])
        self.upper = np.radians([r[1] for r in ranges])
        home = settings["home_leader_raw"]
        self.command = np.array(
            [raw_to_rad(j, float(home[f"{j}.pos"])) for j in SO101_LEADER_JOINTS]
        )
        self.xr_to_robot = np.asarray(settings["xr_to_robot"], dtype=np.float64)
        self.shoulder = model.shoulder_position()
        self.engaged = False
        self.residual = 0.0
        self.target = None
        self._roll_now = 0.0
        self._prev_pressed = {}

    # ---- clutch
    def _engage(self, right: dict, head: dict | None) -> None:
        self.engaged = True
        self.anchor_ctrl = np.asarray(right["p"], dtype=np.float64)
        self.anchor_tcp, self.anchor_pitch = self.model.tcp(self.command[:5])
        self.filtered = self.anchor_tcp.copy()
        self.anchor_wrist_roll = float(self.command[4])
        self.anchor_ctrl_pitch, self.anchor_ctrl_roll = controller_pitch_roll(right["q"])
        self._roll_now = self.anchor_ctrl_roll
        yaw = head_yaw(head["q"]) if (head and self.s["align_to_head_yaw"]) else 0.0
        self.align = _rot_y(-yaw)
        print(f"[quest] Clutch ON  (anchor TCP {np.round(self.anchor_tcp, 3).tolist()} m, "
              f"view yaw {math.degrees(yaw):.0f} deg)")

    def _release(self) -> None:
        self.engaged = False
        print("[quest] Clutch OFF (arm holds its pose)")

    # ---- one control tick
    def update(self, frame: dict | None) -> None:
        right = frame.get("right") if frame else None
        head = frame.get("head") if frame else None
        grip = float(right["buttons"][BTN_GRIP]) if right else 0.0
        want = grip >= float(self.s["clutch_threshold"])
        if want and not self.engaged:
            self._engage(right, head)
        elif not want and self.engaged:
            self._release()

        new = self.command.copy()
        if self.engaged:
            delta_xr = np.asarray(right["p"], dtype=np.float64) - self.anchor_ctrl
            delta = float(self.s["scale"]) * (self.xr_to_robot @ (self.align @ delta_xr))
            target = self.anchor_tcp + delta
            target = self._clamp_workspace(target)

            pitch_now, self._roll_now = controller_pitch_roll(right["q"], self._roll_now)
            target_pitch = self.anchor_pitch
            if self.s["follow_pitch"]:
                target_pitch += float(self.s["pitch_sign"]) * (pitch_now - self.anchor_ctrl_pitch)
            lo, hi = np.radians(self.s["pitch_limits_deg"])
            target_pitch = float(np.clip(target_pitch, lo, hi))

            alpha = float(self.s["target_smoothing"])
            self.filtered = self.filtered + alpha * (target - self.filtered)
            self.target = self.filtered.copy()

            arm, self.residual = self.model.solve(
                self.command[:5], self.filtered, target_pitch, self.lower, self.upper,
                iterations=int(self.s["ik_iterations"]),
            )
            if self.residual > 0.02:
                # Out of reach: let the target follow the arm so it does not
                # "wind up" far away (the arm reacts at once when you come back).
                achieved, _ = self.model.tcp(arm)
                shift = achieved - self.filtered
                self.anchor_tcp = self.anchor_tcp + shift
                self.filtered = achieved
            if self.s["follow_roll"]:
                roll = self.anchor_wrist_roll + float(self.s["roll_sign"]) * _wrap(
                    self._roll_now - self.anchor_ctrl_roll)
                arm[4] = float(np.clip(roll, self.lower[4], self.upper[4]))
            new[:5] = arm

        if right:  # the trigger drives the jaw whether or not the clutch is held
            trigger = float(right["buttons"][BTN_TRIGGER])
            jaw_deg = self.s["jaw_open_deg"] + trigger * (self.s["jaw_closed_deg"] - self.s["jaw_open_deg"])
            new[5] = math.radians(jaw_deg)

        # safety: per-tick step limit and joint limits
        step = math.radians(float(self.s["max_joint_step_deg"]))
        new = self.command + np.clip(new - self.command, -step, step)
        self.command = np.clip(new, self.lower, self.upper)

    def _clamp_workspace(self, target: np.ndarray) -> np.ndarray:
        target = target.copy()
        target[2] = max(target[2], float(self.s["tcp_z_min_m"]))
        offset = target - self.shoulder
        dist = float(np.linalg.norm(offset))
        reach = float(self.s["reach_max_m"])
        if dist > reach:
            target = self.shoulder + offset * (reach / dist)
        return target

    def payload(self, sequence: int) -> dict:
        joints = [float(v) for v in self.command]
        return {
            "sequence": int(sequence),
            "timestamp": time.time(),
            "joint_positions": joints,
            "gripper_position": jaw_openness(joints[5]),
            # The recorder saves these as the dataset action, in the same units
            # Seeed's keyboard mode uses (rad_to_raw of the commanded joints).
            "leader_positions": [rad_to_raw(j, v) for j, v in zip(SO101_LEADER_JOINTS, joints)],
            "source": "so101_quest",
        }

    # ---- button edges (for the optional key sender)
    def button_edges(self, frame: dict | None) -> list[str]:
        edges = []
        if not frame:
            return edges
        for hand, idx, name in (("right", BTN_A_X, "right_a"), ("right", BTN_B_Y, "right_b"),
                                ("left", BTN_A_X, "left_x")):
            ctrl = frame.get(hand)
            pressed = bool(ctrl and len(ctrl.get("pressed", [])) > idx and ctrl["pressed"][idx])
            if pressed and not self._prev_pressed.get(name, False):
                edges.append(name)
            self._prev_pressed[name] = pressed
        return edges


# ===================================================== mock controller input

def _smooth(a: float) -> float:
    a = min(1.0, max(0.0, a))
    return a * a * (3 - 2 * a)


class MockQuest:
    """Scripted controller frames so the pipeline can be tested without a headset.

    Profiles: hold (no controller), axis (direction test), circle (draw a circle).
    """

    BASE = np.array([0.20, 1.00, -0.30])  # right hand in front of the chest (XR metres)
    AXIS_PHASES = (
        ("FORWARD 6 cm", "gripper moves AWAY from the robot base", (0, 0, -0.06), 0, 0, 0),
        ("RIGHT 6 cm", "gripper moves to the ROBOT'S RIGHT (as seen from behind the robot)", (0.06, 0, 0), 0, 0, 0),
        ("UP 6 cm", "gripper moves UP", (0, 0.06, 0), 0, 0, 0),
        ("TILT hand UP 25 deg", "tool tips UP (wrist pitch)", (0, 0, 0), 25, 0, 0),
        ("ROLL hand CLOCKWISE 40 deg", "gripper rolls CLOCKWISE (as seen from behind)", (0, 0, 0), 0, 40, 0),
        ("SQUEEZE trigger", "jaw CLOSES", (0, 0, 0), 0, 0, 1),
    )
    PHASE_S = 4.0  # 1.5 s go, 1 s hold, 1.5 s back

    def __init__(self, profile: str) -> None:
        self.profile = profile
        self.start = time.monotonic()
        self._announced = -1

    def frame(self) -> dict | None:
        t = time.monotonic() - self.start
        if self.profile == "hold":
            return None
        offset, pitch, roll, trig, grip = np.zeros(3), 0.0, 0.0, 0.0, 1.0
        if t < 1.0:
            grip = 0.0  # start with the clutch open, then engage
        elif self.profile == "circle":
            a = (t - 1.0) * 2 * math.pi / 6.0
            offset = np.array([0.05 * math.sin(a), 0.04 * math.sin(2 * a), -0.05 * (1 - math.cos(a))])
        else:  # axis
            k = int((t - 1.0) // self.PHASE_S)
            if k >= len(self.AXIS_PHASES):
                if self._announced != 99:
                    self._announced = 99
                    print("[axis-test] Done. Every phase should have matched its expectation; "
                          "if one did not, see the guide's 'Fix a wrong direction' table.")
                grip = 0.0
            else:
                name, expect, d, p_deg, r_deg, tr = self.AXIS_PHASES[k]
                if k != self._announced:
                    self._announced = k
                    print(f"[axis-test] Phase {k + 1}/{len(self.AXIS_PHASES)}: hand {name} -> "
                          f"EXPECT: {expect}")
                u = (t - 1.0) - k * self.PHASE_S
                w = _smooth(u / 1.5) if u < 2.5 else 1.0 - _smooth((u - 2.5) / 1.5)
                offset = np.asarray(d, dtype=float) * w
                pitch, roll, trig = p_deg * w, r_deg * w, tr * w
        q = self._quat(pitch, roll)
        pos = self.BASE + offset
        buttons = [trig, grip, 0.0, 0.0, 0.0, 0.0]
        return {
            "type": "frame",
            "head": {"p": [0.0, 1.6, 0.0], "q": [0.0, 0.0, 0.0, 1.0]},
            "right": {"p": pos.tolist(), "q": q, "buttons": buttons,
                      "pressed": [b > 0.5 for b in buttons], "axes": [0, 0, 0, 0]},
        }

    @staticmethod
    def _quat(pitch_deg: float, roll_deg: float) -> list[float]:
        # pitch: about +X (tips -Z up); roll: about -Z (clockwise from behind)
        hp, hr = math.radians(pitch_deg) / 2, math.radians(roll_deg) / 2
        qp = np.array([math.sin(hp), 0.0, 0.0, math.cos(hp)])        # x,y,z,w
        qr = np.array([0.0, 0.0, -math.sin(hr), math.cos(hr)])
        # qp * qr (apply roll in the hand frame, then pitch)
        x1, y1, z1, w1 = qp
        x2, y2, z2, w2 = qr
        return [w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
                w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
                w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2]


# ============================================================== HTTPS server

def local_ipv4s() -> list[str]:
    ips = set()
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("8.8.8.8", 80))  # no packet is sent; picks the main adapter
        ips.add(probe.getsockname()[0])
        probe.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    ips.discard("127.0.0.1")
    return sorted(ips)


def ensure_certificate(ips: list[str]) -> tuple[Path, Path]:
    """Create (or refresh) a self-signed certificate that names this PC's IPs."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    CERT_DIR.mkdir(exist_ok=True)
    cert_path, key_path = CERT_DIR / "cert.pem", CERT_DIR / "key.pem"
    if cert_path.exists() and key_path.exists():
        cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
        try:
            names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
            have = {str(ip) for ip in names.get_values_for_type(x509.IPAddress)}
        except x509.ExtensionNotFound:
            have = set()
        not_expired = cert.not_valid_after_utc > datetime.datetime.now(datetime.timezone.utc)
        if set(ips) <= have and not_expired:
            return cert_path, key_path
        print("[quest] This PC's IP address changed: making a new certificate "
              "(accept it again in the Quest Browser)")
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "SO101 Quest bridge")])
    now = datetime.datetime.now(datetime.timezone.utc)
    alt = [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
    alt += [x509.IPAddress(ipaddress.ip_address(ip)) for ip in ips]
    cert = (
        x509.CertificateBuilder()
        .subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(x509.SubjectAlternativeName(alt), critical=False)
        .sign(key, hashes.SHA256())
    )
    key_path.write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    print(f"[quest] Made a self-signed certificate in {CERT_DIR}")
    return cert_path, key_path


async def run_web_server(shared: SharedInput, port: int, stop: threading.Event) -> None:
    from aiohttp import WSMsgType, web

    async def index(_request):
        return web.FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-store"})

    async def ws_handler(request):
        ws = web.WebSocketResponse(heartbeat=5.0, max_msg_size=1 << 16)
        await ws.prepare(request)
        shared.clients += 1
        print(f"[quest] Headset connected from {request.remote} (clients={shared.clients})")
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    try:
                        data = json.loads(msg.data)
                    except json.JSONDecodeError:
                        continue
                    if data.get("type") == "frame":
                        shared.put(data)
                    elif data.get("type") == "hello":
                        print(f"[quest] Page says: {data.get('agent', '')[:90]}")
                elif msg.type == WSMsgType.ERROR:
                    break
        finally:
            shared.clients -= 1
            print(f"[quest] Headset disconnected (clients={shared.clients})")
        return ws

    app = web.Application()
    app.router.add_get("/", index)
    app.router.add_get("/ws", ws_handler)
    ips = local_ipv4s()
    cert_path, key_path = ensure_certificate(ips)
    ssl_ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    ssl_ctx.load_cert_chain(cert_path, key_path)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    try:
        await web.TCPSite(runner, "0.0.0.0", port, ssl_context=ssl_ctx).start()
    except OSError as exc:
        print(f"[quest-error] Cannot open port {port}: {exc.strerror or exc}. "
              f"Another bridge may still be running (close it), or use --https-port {port + 1}.")
        await runner.cleanup()
        stop.set()
        return
    print("[quest] Open ONE of these in the Quest Browser (same Wi-Fi as this PC):")
    for ip in ips or ["<this-PC-IP>"]:
        print(f"          https://{ip}:{port}/")
    print(f"        Desktop test on this PC: https://localhost:{port}/")
    while not stop.is_set():
        await asyncio.sleep(0.2)
    await runner.cleanup()


# ================================================================= main loop

def control_loop(args, settings, model, shared, stop: threading.Event) -> None:
    udp_cfg = json.loads(TELEOP_CONFIG.read_text(encoding="utf-8-sig"))["udp"]
    host = args.host or udp_cfg["host"]
    port = args.udp_port or int(udp_cfg["port"])
    rate = args.rate or float(udp_cfg["send_hz"])
    teleop = QuestTeleop(model, settings)
    keys = KeySender(args.quest_keys, settings["key_window_title"])
    mock = MockQuest(args.mock) if args.mock else None
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    period = 1.0 / rate
    print(f"[quest] Sending to udp://{host}:{port} at {rate:.0f} Hz")
    sequence, next_tick, last_print, last_frames = 0, time.perf_counter(), time.monotonic(), 0
    stale = float(settings["stale_timeout_s"])
    try:
        while not stop.is_set():
            if mock:
                frame = mock.frame()
            else:
                frame, age = shared.get()
                if age > stale:
                    frame = None  # headset gone: release the clutch, hold the pose
            teleop.update(frame)
            for edge in teleop.button_edges(frame):
                key = settings["buttons_to_keys"].get(edge)
                if key:
                    keys.press(key, f"{edge} button")
            out.sendto(encode_payload(teleop.payload(sequence)), (host, port))
            sequence += 1

            now = time.monotonic()
            if now - last_print >= 1.0:
                rx = shared.frames_received - last_frames
                last_frames, last_print = shared.frames_received, now
                tcp, pitch = model.tcp(teleop.command[:5])
                source = f"mock={args.mock}" if mock else f"headset={'yes' if shared.clients else 'no'} rx={rx}/s"
                print(f"[quest] {source} clutch={'ON ' if teleop.engaged else 'off'} "
                      f"tcp={np.round(tcp, 3).tolist()} pitch={math.degrees(pitch):.0f}deg "
                      f"q_deg={np.round(np.degrees(teleop.command), 1).tolist()} "
                      f"ik_err={teleop.residual * 1000:.1f}mm")
            next_tick += period
            time.sleep(max(0.0, next_tick - time.perf_counter()))
            if time.perf_counter() - next_tick > 0.5:  # fell far behind (PC busy)
                next_tick = time.perf_counter()
    finally:
        out.close()


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mock", choices=("hold", "axis", "circle"),
                   help="No headset: send scripted controller motion")
    p.add_argument("--quest-keys", action="store_true",
                   help="Quest A/B/left-X press S/C/R in the Isaac Sim window (Windows)")
    p.add_argument("--kinematics", choices=("auto", "usd", "urdf"), default="auto")
    p.add_argument("--config", type=Path, default=QUEST_CONFIG, help="Quest settings JSON")
    p.add_argument("--https-port", type=int, help="Port for the Quest page (default 8443)")
    p.add_argument("--host", help="UDP host (default from teleop_config_so101.json)")
    p.add_argument("--udp-port", type=int)
    p.add_argument("--rate", type=float)
    p.add_argument("--duration", type=float, help="Stop after this many seconds (tests)")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    settings = load_settings(args.config)
    model = load_model(args.kinematics, SCENE_FILE)
    print(f"[quest-ik] Kinematics: {model.source}")
    shared = SharedInput()
    stop = threading.Event()
    loop_thread = threading.Thread(
        target=control_loop, args=(args, settings, model, shared, stop), daemon=True)
    loop_thread.start()
    started = time.monotonic()
    try:
        if args.mock:
            print(f"[quest] MOCK '{args.mock}': no headset needed; the web server is not started")
            while loop_thread.is_alive():
                if args.duration and time.monotonic() - started > args.duration:
                    break
                time.sleep(0.1)
        else:
            port = args.https_port or int(settings["https_port"])

            async def runner():
                server = asyncio.create_task(run_web_server(shared, port, stop))
                while not server.done():
                    if args.duration and time.monotonic() - started > args.duration:
                        stop.set()
                    await asyncio.sleep(0.1)
                await server

            asyncio.run(runner())
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        loop_thread.join(timeout=2.0)
        print("[quest] Stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### A.4 `scripts\so101_quest_kinematics.py`

```python
#!/usr/bin/env python3
"""SO-101 forward and inverse kinematics for the Meta Quest bridge.

Pure numpy, so it runs in the LeRobot virtual environment (no Isaac Sim).

The forward kinematics (FK) is the same chain Seeed's ``so101_teleop.py``
builds in ``_build_kinematics``/``_fk``: for each of the five arm joints,

    parent  ∘  T(localPos0, localRot0)  ∘  Rz(q)  ∘  T(localPos1, localRot1)^-1

Two sources for the joint frames:

* ``usd``  (exact): read the frames from the project's scene file
  ``scenes/so101_vials_sorting.usda`` with the ``usd-core`` package, exactly
  like the simulator does.  Needs ``uv pip install usd-core`` and the Git LFS
  robot asset (``git lfs pull``).
* ``urdf`` (built-in fallback): the joint origins of TheRobotStudio's
  ``so101_new_calib.urdf`` (the source of NVIDIA's SO-ARM101 USD), with the
  base turned -90 degrees about Z so that the arm reaches toward world -Y,
  the "forward" direction of Seeed's keyboard mode.  Run the bridge's axis
  test (``--mock axis``) once to confirm the directions on your PC.

Inverse kinematics (IK) uses damped least squares on four joints (Rotation,
Pitch, Elbow, Wrist_Pitch) to reach a tool-centre-point (TCP) position and a
tool pitch angle.  Wrist_Roll spins about the tool axis, so it does not move
the TCP and is set directly from the controller's roll.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np


SIM_ARM_JOINTS = ("Rotation", "Pitch", "Elbow", "Wrist_Pitch", "Wrist_Roll")

# Same constants as so101_teleop.py
IK_JOINT_INDICES = (0, 1, 2, 3)
TCP_OFFSET_M = 0.07  # TCP sits 7 cm along the gripper link's local -Z

# Robot placement in the Seeed scene (build_scene_so101.py: SO101_POSITION,
# SO101_YAW_DEG = 0).
SCENE_ROBOT_POSITION = (-0.0208, 0.45, -0.0301)

# Joint origins from so101_new_calib.urdf (xyz in metres, rpy in radians),
# base_link -> shoulder -> upper_arm -> lower_arm -> wrist -> gripper.
URDF_JOINT_ORIGINS = (
    ((0.0388353, -8.97657e-09, 0.0624), (3.14159, 4.18253e-17, -3.14159)),
    ((-0.0303992, -0.0182778, -0.0542), (-1.5708, -1.5708, 0.0)),
    ((-0.11257, -0.028, 1.73763e-16), (-3.63608e-16, 8.74301e-16, 1.5708)),
    ((-0.1349, 0.0052, 3.62355e-17), (4.02456e-15, 8.67362e-16, -1.5708)),
    ((5.55112e-17, -0.0611, 0.0181), (1.5708, 0.0486795, 3.14159)),
)
URDF_BASE_YAW_DEG = -90.0


# ---------------------------------------------------------------- quaternions
# Quaternions are [w, x, y, z], as in so101_teleop.py.

def quat_rotate(q: np.ndarray, v: np.ndarray) -> np.ndarray:
    w, x, y, z = q
    u = np.array([x, y, z])
    return v + 2.0 * np.cross(u, np.cross(u, v) + w * v)


def quat_multiply(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return np.array([
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    ])


def quat_from_rpy(roll: float, pitch: float, yaw: float) -> np.ndarray:
    """URDF fixed-axis roll-pitch-yaw (R = Rz(yaw) Ry(pitch) Rx(roll))."""
    cr, sr = math.cos(roll / 2), math.sin(roll / 2)
    cp, sp = math.cos(pitch / 2), math.sin(pitch / 2)
    cy, sy = math.cos(yaw / 2), math.sin(yaw / 2)
    return np.array([
        cr * cp * cy + sr * sp * sy,
        sr * cp * cy - cr * sp * sy,
        cr * sp * cy + sr * cp * sy,
        cr * cp * sy - sr * sp * cy,
    ])


def quat_yaw(deg: float) -> np.ndarray:
    half = math.radians(deg) / 2.0
    return np.array([math.cos(half), 0.0, 0.0, math.sin(half)])


# ------------------------------------------------------------------ the model

@dataclass
class KinematicsModel:
    frames: list  # [(p0, r0, p1, r1)] per arm joint, quats [w,x,y,z]
    base_pos: np.ndarray
    base_quat: np.ndarray
    source: str

    # ---- forward kinematics (identical math to so101_teleop.py::_fk)
    def fk(self, arm: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        pos = self.base_pos.copy()
        quat = self.base_quat.copy()
        for value, (p0, r0, p1, r1) in zip(arm, self.frames):
            pos = pos + quat_rotate(quat, p0)
            quat = quat_multiply(quat, r0)
            half = 0.5 * float(value)
            quat = quat_multiply(quat, np.array([math.cos(half), 0.0, 0.0, math.sin(half)]))
            r1_inv = np.array([r1[0], -r1[1], -r1[2], -r1[3]])
            pos = pos + quat_rotate(quat, -quat_rotate(r1_inv, p1))
            quat = quat_multiply(quat, r1_inv)
        return pos, quat

    def tcp(self, arm: np.ndarray) -> tuple[np.ndarray, float]:
        """TCP position (world, m) and tool pitch (rad; -pi/2 = pointing down)."""
        pos, quat = self.fk(arm)
        tcp = pos + quat_rotate(quat, np.array([0.0, 0.0, -TCP_OFFSET_M]))
        direction = quat_rotate(quat, np.array([0.0, 0.0, -1.0]))
        pitch = math.asin(max(-1.0, min(1.0, float(direction[2]))))
        return tcp, pitch

    def shoulder_position(self) -> np.ndarray:
        """World position of the Pitch (shoulder_lift) joint axis."""
        pos = self.base_pos + quat_rotate(self.base_quat, self.frames[0][0])
        quat = quat_multiply(self.base_quat, self.frames[0][1])
        return pos + quat_rotate(quat, self.frames[1][0])

    # ---- inverse kinematics (damped least squares, 4 joints, 4-D task)
    def solve(
        self,
        arm_init: np.ndarray,
        target_tcp: np.ndarray,
        target_pitch: float,
        lower: np.ndarray,
        upper: np.ndarray,
        *,
        pitch_weight: float = 0.05,
        damping: float = 0.02,
        iterations: int = 12,
        max_iter_step: float = 0.15,
        tolerance_m: float = 0.0005,
    ) -> tuple[np.ndarray, float]:
        """Return (arm joints, position residual in metres).

        pitch_weight turns radians into metres in the error vector, so a
        1 rad pitch error weighs like a 5 cm position error.
        """
        arm = np.asarray(arm_init, dtype=np.float64).copy()
        eps = 1e-4
        residual = float("inf")
        for _ in range(iterations):
            tcp, pitch = self.tcp(arm)
            error = np.concatenate((target_tcp - tcp, [pitch_weight * (target_pitch - pitch)]))
            residual = float(np.linalg.norm(error[:3]))
            if residual < tolerance_m and abs(error[3]) < pitch_weight * 0.01:
                break
            jac = np.zeros((4, len(IK_JOINT_INDICES)))
            for col, idx in enumerate(IK_JOINT_INDICES):
                probe = arm.copy()
                probe[idx] += eps
                tcp_p, pitch_p = self.tcp(probe)
                jac[:3, col] = (tcp_p - tcp) / eps
                jac[3, col] = pitch_weight * (pitch_p - pitch) / eps
            jt = jac.T
            try:
                delta = np.linalg.solve(jt @ jac + damping**2 * np.eye(len(IK_JOINT_INDICES)), jt @ error)
            except np.linalg.LinAlgError:
                break
            delta = np.clip(delta, -max_iter_step, max_iter_step)
            for col, idx in enumerate(IK_JOINT_INDICES):
                arm[idx] = float(np.clip(arm[idx] + delta[col], lower[idx], upper[idx]))
        tcp, _ = self.tcp(arm)
        return arm, float(np.linalg.norm(target_tcp - tcp))


def urdf_model() -> KinematicsModel:
    frames = []
    for xyz, rpy in URDF_JOINT_ORIGINS:
        frames.append((np.array(xyz, dtype=np.float64), quat_from_rpy(*rpy),
                       np.zeros(3), np.array([1.0, 0.0, 0.0, 0.0])))
    return KinematicsModel(
        frames=frames,
        base_pos=np.array(SCENE_ROBOT_POSITION, dtype=np.float64),
        base_quat=quat_yaw(URDF_BASE_YAW_DEG),
        source="urdf (built-in so101_new_calib table)",
    )


def usd_model(scene_path: Path) -> KinematicsModel:
    """Read the joint frames exactly as so101_teleop.py::_build_kinematics."""
    from pxr import Usd, UsdGeom  # usd-core

    stage = Usd.Stage.Open(str(scene_path))
    if stage is None:
        raise RuntimeError(f"Cannot open {scene_path}")
    frames = []
    for name in SIM_ARM_JOINTS:
        joint = stage.GetPrimAtPath(f"/World/Robot/joints/{name}")
        if not joint.IsValid():
            raise RuntimeError(
                f"Joint /World/Robot/joints/{name} not found; is the robot asset pulled with git lfs?"
            )
        p0 = joint.GetAttribute("physics:localPos0").Get()
        q0 = joint.GetAttribute("physics:localRot0").Get()
        p1 = joint.GetAttribute("physics:localPos1").Get()
        q1 = joint.GetAttribute("physics:localRot1").Get()
        if None in (p0, q0, p1, q1):
            raise RuntimeError(f"Joint {name} has no authored frames")
        frames.append((
            np.asarray(p0, dtype=np.float64),
            np.array([q0.GetReal(), *q0.GetImaginary()], dtype=np.float64),
            np.asarray(p1, dtype=np.float64),
            np.array([q1.GetReal(), *q1.GetImaginary()], dtype=np.float64),
        ))
    root = stage.GetPrimAtPath("/World/Robot")
    ops = UsdGeom.Xformable(root).GetOrderedXformOps()
    base_pos = np.asarray(ops[0].Get(), dtype=np.float64)
    orient = ops[1].Get()
    base_quat = np.array([orient.GetReal(), *orient.GetImaginary()], dtype=np.float64)
    return KinematicsModel(frames, base_pos, base_quat, source=f"usd ({scene_path.name})")


def load_model(choice: str, scene_path: Path) -> KinematicsModel:
    """choice: 'auto' | 'usd' | 'urdf'."""
    if choice in ("auto", "usd"):
        try:
            return usd_model(scene_path)
        except Exception as exc:  # usd-core missing, LFS asset missing, ...
            if choice == "usd":
                raise
            print(f"[quest-ik] USD kinematics unavailable ({type(exc).__name__}: {exc}); "
                  "using the built-in URDF table")
    return urdf_model()
```

### A.5 `scripts\quest_ws_probe.py`

```python
#!/usr/bin/env python3
"""Pretend to be the Quest: send scripted controller frames to a running bridge.

Tests the HTTPS + WebSocket path of so101_quest_bridge.py without a headset.
Start the bridge normally (no --mock) in one terminal, then in another:

    python scripts/quest_ws_probe.py                 # axis test over wss://localhost:8443
    python scripts/quest_ws_probe.py --profile circle --seconds 20
"""

from __future__ import annotations

import argparse
import asyncio
import json
import ssl
import time

from so101_quest_bridge import MockQuest


async def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default="wss://localhost:8443/ws")
    p.add_argument("--profile", choices=("axis", "circle"), default="axis")
    p.add_argument("--seconds", type=float, default=27.0)
    p.add_argument("--hz", type=float, default=72.0)
    args = p.parse_args()

    import aiohttp

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE  # the bridge uses a self-signed certificate
    mock = MockQuest(args.profile)
    sent = 0
    async with aiohttp.ClientSession() as session:
        async with session.ws_connect(args.url, ssl=ctx) as ws:
            await ws.send_str(json.dumps({"type": "hello", "agent": "quest_ws_probe.py"}))
            print(f"[probe] Connected to {args.url}; sending '{args.profile}' for {args.seconds:.0f} s")
            end = time.monotonic() + args.seconds
            while time.monotonic() < end:
                frame = mock.frame()
                if frame is not None:
                    await ws.send_str(json.dumps(frame))
                    sent += 1
                await asyncio.sleep(1.0 / args.hz)
    print(f"[probe] Done: {sent} frames sent")


if __name__ == "__main__":
    asyncio.run(main())
```

### A.6 `scripts\quest_web\index.html`

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SO-101 Quest teleop</title>
<style>
  body { font-family: system-ui, sans-serif; background: #111; color: #eee; margin: 0; padding: 32px; }
  h1 { font-size: 30px; margin: 0 0 8px; }
  p { font-size: 20px; line-height: 1.4; max-width: 900px; }
  .row { display: flex; gap: 20px; margin: 24px 0; flex-wrap: wrap; }
  button { font-size: 26px; padding: 22px 34px; border-radius: 14px; border: 0; cursor: pointer; }
  #ar { background: #2e7d32; color: #fff; }
  #vr { background: #455a64; color: #fff; }
  button:disabled { opacity: 0.35; cursor: default; }
  #status { font-size: 22px; padding: 14px 18px; background: #222; border-radius: 10px; display: inline-block; }
  .ok { color: #8bc34a; } .bad { color: #ff8a65; }
  table { font-size: 19px; border-collapse: collapse; margin-top: 12px; }
  td { padding: 6px 18px 6px 0; }
</style>
</head>
<body>
<h1>SO-101 Quest teleop</h1>
<div id="status">Starting...</div>
<div class="row">
  <button id="ar" disabled>Start (passthrough)</button>
  <button id="vr" disabled>Start (VR)</button>
</div>
<p>Use <b>passthrough</b> so you can see the Isaac Sim monitor. Stand behind the robot's position,
facing the same way as the robot, then press Start. Press the Meta button to stop.</p>
<table>
  <tr><td><b>Right grip</b> (hold)</td><td>the arm follows your hand; release to pause</td></tr>
  <tr><td><b>Right trigger</b></td><td>close the gripper</td></tr>
  <tr><td><b>Tilt / roll your hand</b></td><td>tool pitch / wrist roll</td></tr>
  <tr><td><b>A / B / left X</b></td><td>record S / cancel C / reset R (only if the bridge runs with --quest-keys)</td></tr>
</table>

<script>
"use strict";
const statusEl = document.getElementById("status");
const arBtn = document.getElementById("ar");
const vrBtn = document.getElementById("vr");
let ws = null, wsOpen = false, session = null, refSpace = null, gl = null;
let lastSend = 0, sent = 0, prevGrip = { left: false, right: false };

function setStatus(html) { statusEl.innerHTML = html; }

function connect() {
  ws = new WebSocket(`wss://${location.host}/ws`);
  ws.onopen = () => {
    wsOpen = true;
    ws.send(JSON.stringify({ type: "hello", agent: navigator.userAgent }));
    refresh();
  };
  ws.onclose = () => { wsOpen = false; refresh(); setTimeout(connect, 1000); };
  ws.onerror = () => { /* onclose follows and reconnects */ };
}

let arOk = false, vrOk = false;
async function checkXR() {
  if (!navigator.xr) { refresh(); return; }
  try { arOk = await navigator.xr.isSessionSupported("immersive-ar"); } catch (e) { arOk = false; }
  try { vrOk = await navigator.xr.isSessionSupported("immersive-vr"); } catch (e) { vrOk = false; }
  refresh();
}

function refresh() {
  const link = wsOpen ? '<span class="ok">bridge connected</span>' : '<span class="bad">bridge not connected (retrying)</span>';
  let xr;
  if (!navigator.xr) xr = '<span class="bad">WebXR not available: open this page in the Quest Browser over https</span>';
  else if (session) xr = `<span class="ok">XR running, ${sent} frames sent</span>`;
  else xr = (arOk || vrOk) ? '<span class="ok">WebXR ready</span>' : '<span class="bad">no immersive mode reported</span>';
  setStatus(`${link} &nbsp;|&nbsp; ${xr}`);
  arBtn.disabled = !arOk || !!session;
  vrBtn.disabled = !vrOk || !!session;
}

async function start(mode) {
  try {
    session = await navigator.xr.requestSession(mode, { optionalFeatures: ["local-floor"] });
  } catch (e) { setStatus(`<span class="bad">Could not start ${mode}: ${e.message}</span>`); session = null; return; }
  const canvas = document.createElement("canvas");
  gl = canvas.getContext("webgl", { xrCompatible: true, alpha: true });
  await gl.makeXRCompatible();
  session.updateRenderState({ baseLayer: new XRWebGLLayer(session, gl) });
  try { refSpace = await session.requestReferenceSpace("local-floor"); }
  catch (e) { refSpace = await session.requestReferenceSpace("local"); }
  session.addEventListener("end", () => { session = null; refresh(); });
  refresh();
  const transparent = mode === "immersive-ar";
  session.requestAnimationFrame((t, f) => onFrame(t, f, transparent));
}

function poseOf(space, frame) {
  const pose = frame.getPose(space, refSpace);
  if (!pose) return null;
  const p = pose.transform.position, q = pose.transform.orientation;
  return { p: [p.x, p.y, p.z], q: [q.x, q.y, q.z, q.w] };
}

function onFrame(time, frame, transparent) {
  const s = frame.session;
  s.requestAnimationFrame((t, f) => onFrame(t, f, transparent));
  const layer = s.renderState.baseLayer;
  gl.bindFramebuffer(gl.FRAMEBUFFER, layer.framebuffer);
  if (transparent) gl.clearColor(0, 0, 0, 0); else gl.clearColor(0.08, 0.09, 0.1, 1);
  gl.clear(gl.COLOR_BUFFER_BIT);

  const msg = { type: "frame", t: time };
  const viewer = frame.getViewerPose(refSpace);
  if (viewer) {
    const p = viewer.transform.position, q = viewer.transform.orientation;
    msg.head = { p: [p.x, p.y, p.z], q: [q.x, q.y, q.z, q.w] };
  }
  for (const src of s.inputSources) {
    if (!src.gripSpace || !src.gamepad || (src.handedness !== "left" && src.handedness !== "right")) continue;
    const pose = poseOf(src.gripSpace, frame);
    if (!pose) continue;
    const gp = src.gamepad;
    pose.buttons = Array.from(gp.buttons, b => b.value);
    pose.pressed = Array.from(gp.buttons, b => b.pressed);
    pose.axes = Array.from(gp.axes);
    msg[src.handedness] = pose;
    const grip = (pose.buttons[1] || 0) > 0.5;
    if (grip && !prevGrip[src.handedness] && gp.hapticActuators && gp.hapticActuators[0]) {
      try { gp.hapticActuators[0].pulse(0.6, 40); } catch (e) { /* no haptics */ }
    }
    prevGrip[src.handedness] = grip;
  }
  if (wsOpen && time - lastSend >= 10) {  // at most about 100 messages per second
    ws.send(JSON.stringify(msg));
    lastSend = time;
    sent++;
  }
}

arBtn.onclick = () => start("immersive-ar");
vrBtn.onclick = () => start("immersive-vr");
setInterval(() => { if (session) refresh(); }, 1000);
connect();
checkXR();
</script>
</body>
</html>
```
