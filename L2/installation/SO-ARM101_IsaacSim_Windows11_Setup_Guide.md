# SO-ARM101 × Isaac Sim — Windows 11 Setup Guide

26 Nov 2026 · Wee Chee Hong

## Overview

The Seeed SO-ARM101 Isaac Sim workflow runs on Windows 11 natively, with five small changes to the repo. The [Seeed Studio guide](https://wiki.seeedstudio.com/soarm101_isaac_sim_dli/) targets Ubuntu 22.04/24.04; Isaac Sim 6.1 itself [supports Windows 11](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/installation/requirements.html) (not Windows 10).

The project uses two Python environments that talk over UDP on 127.0.0.1:5015:

- **Isaac Sim Python** (`C:\isaacsim\python.bat`) runs the scene, cameras and recorder (`scripts\so101_teleop.py`).
- **LeRobot venv** (`rebot_lerobot\.venv`) runs the leader-arm bridge and the dataset writer, which Isaac Sim launches as subprocesses.

I read the repo source to find what breaks on Windows:

| Linux assumption in the repo | Effect on Windows | Fix in this guide |
|---|---|---|
| `run_so101.sh` is a bash script calling `isaacsim/python.sh` | Cannot run in PowerShell | Add a `run_so101.bat` wrapper (step 4.3) |
| `config/teleop_config_so101.json` points to `../rebot_lerobot/.venv/bin/python` | `FileNotFoundError: LeRobot Python was not found` | Point it to `.venv/Scripts/python.exe` (step 4.4) |
| Bridge auto-scans `/dev/ttyUSB*` and `/dev/ttyACM*` | No port found; COM ports never detected | Always pass `--leader-port COMx` (and `--follower-port COMy`) |
| Bridge checks port with `os.access(...)` before opening | Can raise a false `PermissionError` on COM ports | Skip that check on Windows (step 4.5) |
| `--test-recording` creates temp data in `/tmp` | `FileNotFoundError` if `C:\tmp` is missing | Create `C:\tmp` once (step 4.6) |
| `scripts/dataset_writer_so101.py` passes `vcodec=` to LeRobot (all platforms) | `TypeError: unexpected keyword argument 'vcodec'`; no dataset saved | Patch the writer for LeRobot 0.7.1 (step 4.7) |

All commands are for **PowerShell** (Windows Terminal). Run it as a normal user unless a step says otherwise.

## Install locations

LeRobot is **not** installed inside Isaac Sim. The setup uses three separate folders: Isaac Sim on its own in `C:\isaacsim`, and the project repo and the LeRobot workspace side by side in your user folder. They must be side by side because the repo's config finds the venv at `../rebot_lerobot`.

```text
C:\isaacsim\                                ← Isaac Sim 6.1 (Section 2). Isaac Sim files only

C:\Users\<you>\                             ← %USERPROFILE%, same as $HOME in PowerShell
├── rebot-arm-dli-isaacsim\                 ← project repo (Section 3)
│   ├── run_so101.bat                       ← created in step 4.3
│   ├── config\teleop_config_so101.json     ← edited in step 4.4
│   ├── scripts\                            ← so101_leader_bridge.py edited in step 4.5
│   └── datasets\so101_vials_front_side\    ← recorded episodes (Section 6)
└── rebot_lerobot\                          ← LeRobot workspace (Section 4)
    ├── lerobot\                            ← Seeed LeRobot source (git clone)
    ├── .venv\                              ← Python 3.12 venv: LeRobot + feetech-servo-sdk
    └── outputs\train\act_so101\            ← trained policy (Section 9)
```

| Component | Where it goes | Installed in | Python it runs on |
|---|---|---|---|
| Isaac Sim 6.1 | `C:\isaacsim` | Section 2 (unzip) | Its own bundled Python, `C:\isaacsim\python.bat` |
| SO-ARM101 project repo | `%USERPROFILE%\rebot-arm-dli-isaacsim` | Section 3 (git clone) | Isaac Sim's Python, started by `run_so101.bat` |
| LeRobot source | `%USERPROFILE%\rebot_lerobot\lerobot` | Step 4.1 (git clone) | The LeRobot venv |
| LeRobot venv (LeRobot, feetech-servo-sdk, PyTorch) | `%USERPROFILE%\rebot_lerobot\.venv` | Steps 4.1–4.2 | `rebot_lerobot\.venv\Scripts\python.exe` (3.12) |
| Python 3.12 used by the venv | uv's managed-Python folder (`uv python dir` shows it) | Step 4.1, automatic | Not applicable |
| Git, Git LFS, uv, FFmpeg | winget's default locations (Git: `C:\Program Files\Git`) | Section 1 | Not applicable (tools on PATH) |
| Arm calibration files | `%USERPROFILE%\.cache\huggingface\lerobot\calibration` | Section 5, automatic | Not applicable |
| Recorded datasets | `%USERPROFILE%\rebot-arm-dli-isaacsim\datasets` | Section 6 | Not applicable |
| Test-recording scratch | `C:\tmp` | Step 4.6 | Not applicable |

Three rules:

- Do not clone the repo or create `rebot_lerobot` inside `C:\isaacsim`. Keep that folder for Isaac Sim only, so you can reinstall or upgrade it without losing your work.
- Do not install LeRobot into Isaac Sim's Python (no `C:\isaacsim\python.bat -m pip install ...`). Isaac Sim's bundled Python stays untouched; LeRobot lives in its own venv, and the two talk over UDP.
- Keep `rebot-arm-dli-isaacsim` and `rebot_lerobot` in the same parent folder with those exact names. To use another drive (for example `D:\robotics\`), move both together, or pass `--leader-python <path>\rebot_lerobot\.venv\Scripts\python.exe` on every launch.

## 1. Prerequisites

You need Windows 11 64-bit, an NVIDIA RTX GPU with at least 12 GB VRAM, and about 60 GB free on C:. Seeed warns that 8 GB VRAM can freeze the desktop; NVIDIA's own minimum for Isaac Sim 6.1 is an RTX 4080 with 16 GB, 32 GB RAM and a 4-core CPU.

**8 GB laptop GPUs.** The field-test laptop had an RTX 5060 Laptop GPU with 8 GB. The compatibility checker reported FAILED on VRAM only, and Isaac Sim still ran. On 8 GB, add `--single-viewport --realtime-renderer` to every `run_so101.bat` launch, and record with the Isaac Sim window open (Sections 6 and 8).

**NVIDIA driver.** Isaac Sim 6.1 is validated on Windows driver **595.97** ([requirements](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/installation/requirements.html)). Check yours:

```powershell
nvidia-smi
```

**Tools.** Install Git (includes Git LFS), uv and FFmpeg with winget, then close and reopen PowerShell so the new PATH loads:

```powershell
winget install --id Git.Git -e
winget install --id astral-sh.uv -e
winget install --id Gyan.FFmpeg -e
```

Allow PowerShell to run the venv activation script (once per user), and let Git handle long paths:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
git config --global core.longpaths true
```

Check everything is on PATH:

```powershell
git --version; git lfs version; uv --version; ffmpeg -version | Select-Object -First 1
```

You do not need to install Python yourself: uv downloads Python 3.12 for the LeRobot venv, and Isaac Sim ships its own Python.

**Optional hardware.** SO-ARM101 leader arm (for physical teleoperation) and follower arm (for real-plus-sim mode), each on its own USB cable.

## 2. Install Isaac Sim 6.1

Install the Windows standalone build into `C:\isaacsim`, the short path NVIDIA uses in its [Windows quick install](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/installation/quick-install.html).

**Installs to:** `C:\isaacsim`, for Isaac Sim only. The project repo and LeRobot go in your user folder (Sections 3 and 4), not here.

**Version.** Seeed tested Isaac Sim 6.1. The field test for this guide used 6.2.0, and the steps below worked with it. Check yours with `Get-Content C:\isaacsim\VERSION`.

1. Download **`isaac-sim-standalone-6.1.0-windows-x86_64.zip`** from the [Isaac Sim download page](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/download.html) into your Downloads folder. This replaces the Linux `isaac-sim-standalone-6.1.0-linux-x86_64.zip`.
2. Extract and run the post-install script. Windows 11's built-in `tar` replaces `unzip`:

```powershell
New-Item -ItemType Directory -Force C:\isaacsim
cd $HOME\Downloads
tar -xvzf "isaac-sim-standalone-6.1.0-windows-x86_64.zip" -C C:\isaacsim
cd C:\isaacsim
.\post_install.bat
```

3. Check compatibility. Expected result: `System checking result: PASSED`.

```powershell
cd C:\isaacsim
.\isaac-sim.compatibility_check.bat
```

4. Launch once to build the shader cache. The first launch can take several minutes; wait for the app to finish loading, then close it.

```powershell
.\isaac-sim.bat
```

5. Confirm Isaac Sim's own Python works. On Windows it is `python.bat`, not `python.sh`:

```powershell
C:\isaacsim\python.bat -c "import sys; print(sys.version)"
```

If you install somewhere other than `C:\isaacsim`, set `ISAACSIM_ROOT` for your user so the launcher in step 4.3 finds it:

```powershell
[Environment]::SetEnvironmentVariable("ISAACSIM_ROOT", "D:\isaacsim", "User")
```

## 3. Get the code (Git LFS required)

**Installs to:** `%USERPROFILE%\rebot-arm-dli-isaacsim` (for example `C:\Users\<you>\rebot-arm-dli-isaacsim`). The `cd $HOME` line makes `git clone` create it there.

Clone the project into your user folder and pull the LFS assets (Git for Windows already includes Git LFS, so there is no `apt install`):

```powershell
cd $HOME
git clone https://github.com/Seeed-Projects/rebot-arm-dli-isaacsim.git
cd rebot-arm-dli-isaacsim
git lfs install
git lfs pull
```

Verify the assets. Expected: about **157 MB**, and the USD header reads **`PXR-USDC`**. If you see `version` instead, run `git lfs pull` again.

```powershell
"{0:N0} MB" -f ((Get-ChildItem assets -Recurse -File | Measure-Object Length -Sum).Sum / 1MB)

$f = [IO.File]::OpenRead("$PWD\assets\so101\SO-ARM101-USD-NO-CAMERA.usd"); $b = New-Object byte[] 8; [void]$f.Read($b, 0, 8); $f.Close(); [Text.Encoding]::ASCII.GetString($b)
```

## 4. Set up LeRobot and apply the Windows fixes

### 4.1 Create the LeRobot venv

**Installs to:** `%USERPROFILE%\rebot_lerobot`, next to `rebot-arm-dli-isaacsim`, not inside it and not inside `C:\isaacsim`. This folder will hold `lerobot\` (the source) and `.venv\` (the Python 3.12 environment).

```powershell
New-Item -ItemType Directory -Force $HOME\rebot_lerobot
cd $HOME\rebot_lerobot
git clone https://github.com/Seeed-Projects/lerobot.git
uv venv --python 3.12 .venv
.\.venv\Scripts\Activate.ps1
```

On Windows the venv's Python is `.venv\Scripts\python.exe`, not `.venv/bin/python`. Every later `source ~/rebot_lerobot/.venv/bin/activate` becomes `& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1`.

### 4.2 Install LeRobot and the Feetech servo SDK

**Installs into:** `%USERPROFILE%\rebot_lerobot\.venv` only. Run these with the venv active (the prompt starts with `(.venv)`) and from inside `rebot_lerobot`, never with `C:\isaacsim\python.bat`.

```powershell
uv pip install -e ".\lerobot[dataset,viz,training,feetech,hardware]"
uv pip install feetech-servo-sdk
python -c "import lerobot, rustypot, scservo_sdk; print('LeRobot OK')"
```

The extras matter: `feetech` adds `rustypot`, the motor library this LeRobot version (0.7.1) uses to talk to SO-101 servos, and without it calibration and teleoperation fail. `hardware` adds keyboard control for `lerobot-record`, and `training` adds `accelerate` for `lerobot-train`. Seeed's original command installs none of them; `feetech-servo-sdk` is kept because Seeed lists it, but this LeRobot no longer uses it.

### 4.3 Replace `run_so101.sh` with `run_so101.bat`

`run_so101.sh` only calls Isaac Sim's Python on `scripts/so101_teleop.py`. This batch file does the same on Windows and passes every flag through:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
$bat = @'
@echo off
setlocal
if not defined ISAACSIM_ROOT set "ISAACSIM_ROOT=C:\isaacsim"
set "PYTHONUNBUFFERED=1"
if not exist "%ISAACSIM_ROOT%\python.bat" (
  echo [error] Isaac Sim Python was not found: %ISAACSIM_ROOT%\python.bat
  echo [hint] Set ISAACSIM_ROOT to your Isaac Sim folder
  exit /b 1
)
cd /d "%~dp0"
call "%ISAACSIM_ROOT%\python.bat" "%~dp0scripts\so101_teleop.py" %*
exit /b %ERRORLEVEL%
'@
Set-Content -Path run_so101.bat -Value ($bat -replace "`r?`n", "`r`n") -Encoding ASCII
```

From now on, every `./run_so101.sh ...` becomes `.\run_so101.bat ...` with the same flags.

### 4.4 Point the config at the Windows venv Python

Isaac Sim starts the leader bridge and the dataset writer with the Python named in `config/teleop_config_so101.json`. Change it to the Windows path:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
$cfg = "config\teleop_config_so101.json"
(Get-Content $cfg -Raw).Replace("../rebot_lerobot/.venv/bin/python", "../rebot_lerobot/.venv/Scripts/python.exe") | Set-Content $cfg -Encoding ASCII -NoNewline
Select-String -Path $cfg -Pattern '"python"'
```

Expected: `"python": "../rebot_lerobot/.venv/Scripts/python.exe"`. Keep `-Encoding ASCII`: Windows PowerShell 5.1's `UTF8` adds a byte-order mark, which makes Python's `json.loads` fail. (Alternative without editing: add `--leader-python $HOME\rebot_lerobot\.venv\Scripts\python.exe` to every launch.)

### 4.5 Skip the Linux serial-permission check

The bridge calls `os.access(port, ...)` before opening the arm. That check is meant for `/dev/tty*` files and can wrongly reject `COM` ports. Skip it on Windows (pyserial still reports real errors when it opens the port):

```powershell
$br = "scripts\so101_leader_bridge.py"
(Get-Content $br -Raw) -replace 'if not os\.access\((\w+), os\.R_OK \| os\.W_OK\):', 'if os.name != "nt" and not os.access($1, os.R_OK | os.W_OK):' | Set-Content $br -Encoding ASCII -NoNewline
(Select-String -Path $br -Pattern 'os.name != "nt"').Count
```

Expected output: `2` (one leader check, one follower check).

### 4.6 Create `C:\tmp` for test recordings

`--test-recording` writes its throwaway dataset under `/tmp`, which Windows resolves to `C:\tmp`:

```powershell
New-Item -ItemType Directory -Force C:\tmp
```

### 4.7 Update the dataset writer for the current LeRobot

This fix is needed on Linux too, not only Windows. The repo's `scripts/dataset_writer_so101.py` was written for an older LeRobot. The LeRobot installed in step 4.2 (0.7.1) replaced the `vcodec=` argument with `rgb_encoder=`, and adding episodes to an existing dataset now needs `LeRobotDataset.resume()`. Without this patch, every recording ends with `TypeError: LeRobotDataset.create() got an unexpected keyword argument 'vcodec'` and no dataset is saved.

```powershell
cd $HOME\rebot-arm-dli-isaacsim
$w = "scripts\dataset_writer_so101.py"
$s = Get-Content $w -Raw
$s = $s.Replace("from lerobot.datasets.lerobot_dataset import LeRobotDataset", "from lerobot.datasets.lerobot_dataset import LeRobotDataset`r`nfrom lerobot.configs.video import RGBEncoderConfig")
$s = $s.Replace('vcodec="h264",', 'rgb_encoder=RGBEncoderConfig(vcodec="h264"),')
$s = $s.Replace("dataset = LeRobotDataset(", "dataset = LeRobotDataset.resume(")
Set-Content $w $s -Encoding ASCII -NoNewline
(Select-String -Path $w -Pattern "RGBEncoderConfig|LeRobotDataset\.resume\(").Count
```

Expected output: `4`. I tested the patched writer with LeRobot 0.7.1: three episodes were written into one dataset (H.264 video), then loaded and decoded the same way the replay script does.

Steps 4.4, 4.5 and 4.7 edit tracked repo files (4.3 only adds a new file). Before a later `git pull`, run `git stash`, pull, then `git stash pop` (or redo the three steps).

## 5. Connect and calibrate the SO-ARM101

Plug in each arm, then find its COM port. `lerobot-find-port` supports Windows (it lists COM ports instead of `/dev/tty*`); unplug the arm when it asks, and it names the port that disappeared. You can also check **Device Manager → Ports (COM & LPT)**.

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
lerobot-find-port
```

The examples below use **COM4 = leader** and **COM3 = follower**. Replace them with your ports.

Calibrate the leader arm:

```powershell
lerobot-calibrate `
  --teleop.type=so101_leader `
  --teleop.port=COM4 `
  --teleop.id=so101_leader
```

Calibrate the follower arm:

```powershell
lerobot-calibrate `
  --robot.type=so101_follower `
  --robot.port=COM3 `
  --robot.id=so101_follower
```

For each arm: move every joint to the middle of its range and press Enter, then move each joint through its full range and press Enter to save. No `dialout` group or `chmod` is needed on Windows.

## 6. Teleoperate and collect data

Run all launches from the project folder. Always pass the port explicitly, because the repo's auto-detection only scans Linux device names.

```powershell
cd $HOME\rebot-arm-dli-isaacsim
```

| Mode | Windows command |
|---|---|
| Physical leader, sim only | `.\run_so101.bat --leader-port COM4 --no-follower` |
| Physical leader + real follower + sim | `.\run_so101.bat --leader-port COM4 --follower-port COM3` |
| Keyboard only (no arm) | `.\run_so101.bat --no-start-bridge`, then click the viewport and press `Y` |

The Isaac Sim viewport must have keyboard focus. Keyboard, reset (`R`) and recording keys are unchanged from Linux; use [Section 6 of the Seeed guide](https://wiki.seeedstudio.com/soarm101_isaac_sim_dli/) for the key map, or Appendix A.3 of this guide. Episodes are saved to `datasets\so101_vials_front_side` with repo ID `local/so101_vials_front_side`.

**8 GB GPU or slow PC:** add `--single-viewport --realtime-renderer` to any command above, for example `.\run_so101.bat --leader-port COM4 --no-follower --single-viewport --realtime-renderer`.

**Record with the Isaac Sim window open.** Do not add `--headless` when recording. On the field-test laptop (Isaac Sim 6.2.0, Real-Time renderer), headless recording saved the same camera picture in every frame while the joints moved. Check every new dataset with `check_frames.py` (step 8.1).

### 6.1 Choose where episodes are saved

Two flags on `run_so101.bat` decide where a session's episodes go: `--dataset-root` (the folder) and `--repo-id` (the dataset's name in LeRobot). Without them, the defaults from `config\domain_randomization_so101.json` apply: `datasets\so101_vials_front_side` inside the project folder, named `local/so101_vials_front_side`.

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101.bat --leader-port COM4 --no-follower --single-viewport --realtime-renderer `
  --dataset-root datasets\so101_vials_lesson1 `
  --repo-id local/so101_vials_lesson1 `
  --task-name "Put the three vials into the vial rack"
```

- **Relative paths** count from the project folder (`run_so101.bat` changes into it first). Absolute paths also work, for example `--dataset-root D:\so101_data\vials_lesson1`.
- **Same folder again** adds new episodes to the existing dataset, so one dataset can span several sessions. A new folder starts a new dataset on the first saved episode.
- **Do not create the folder yourself.** An existing folder that is not yet a LeRobot dataset is refused with `Dataset directory exists but is not a valid LeRobot dataset`.
- **`.<name>_staging`** appears next to the dataset while episodes are converted, and is removed after each one is saved. Leave it alone.
- **`--task-name`** sets the task text saved with every episode; VLAs such as SmolVLA read it (optional for ACT).
- **To change the default for every session**, edit `"dataset_root"` and `"repo_id"` in the `"recording"` section of `config\domain_randomization_so101.json`, saved without a byte-order mark (see step 4.4).

Use the same folder and name later: `--dataset.repo_id=local/so101_vials_lesson1` and `"--dataset.root=$HOME\rebot-arm-dli-isaacsim\datasets\so101_vials_lesson1"` for training (Section 9), and that folder for `check_frames.py` (step 8.1).

## 7. Inspect and replay the dataset

Check that video and actions stay in sync:

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
lerobot-dataset-viz `
  --repo-id local/so101_vials_front_side `
  --root "$HOME\rebot-arm-dli-isaacsim\datasets\so101_vials_front_side" `
  --mode local `
  --episode-index 0
```

Replay an episode in Isaac Sim. **Terminal 1** starts the receiver:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101.bat --no-start-bridge --no-recording --no-dr
```

**Terminal 2** sends the recorded actions. `PYTHONPATH=scripts python ...` becomes a `$env:` assignment:

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
cd $HOME\rebot-arm-dli-isaacsim
$env:PYTHONPATH = "scripts"
python scripts\replay_episode_so101.py --episode 0
Remove-Item Env:PYTHONPATH
```

## 8. Validate without hardware

These use a mock leader, so no arm or COM port is needed:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101.bat --headless --realtime-renderer --test
```

Skip `--test-recording` in headless mode. Its `images_ok` check only measures detail in each picture, so it passes even when every frame is the same. The smoke test below checks recording properly.

Generate a two-episode smoke-test dataset **with the Isaac Sim window open**, and leave the window alone until it closes itself:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
Remove-Item -Recurse -Force datasets\so101_vials_smoke_test, datasets\.so101_vials_smoke_test_staging -ErrorAction SilentlyContinue
.\run_so101.bat --single-viewport --realtime-renderer --auto-record 2 `
  --dataset-root datasets\so101_vials_smoke_test `
  --repo-id local/so101_vials_smoke_test
```

It worked when the log shows `[dataset-writer] episode=0, frames=166`, then `episode=1`, and `[dataset] Episode saved; total completed: 2`, with no `[dataset-error]`. `success=False` and `in_rack=0/3` are expected: the mock leader replays a fixed motion and never places the vials.

### 8.1 Check that the camera frames change

Create the checker once in the LeRobot folder, then run it on any new dataset:

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
cd $HOME\rebot_lerobot
@'
import sys
from pathlib import Path
import numpy as np
from lerobot.datasets.lerobot_dataset import LeRobotDataset

root = Path(sys.argv[1]).resolve()
ep = int(sys.argv[2]) if len(sys.argv) > 2 else 0
ds = LeRobotDataset(repo_id="local/check", root=root, episodes=[ep])
n = len(ds)
idx = sorted({0, n // 4, n // 2, 3 * n // 4, n - 1})
frames = {i: ds[i] for i in idx}
first = frames[idx[0]]
print(f"episode {ep}: {n} frames")
for cam in ("front", "external"):
    key = f"observation.images.{cam}"
    a = first[key].numpy()
    diffs = [float(np.abs(frames[i][key].numpy() - a).mean() * 255) for i in idx[1:]]
    print(f"{cam:9s} change vs frame 0 at frames {idx[1:]}: " + ", ".join(f"{d:.1f}" for d in diffs))
s0 = first["observation.state"].numpy()
print("state change vs frame 0:", ", ".join(f"{float(np.abs(frames[i]['observation.state'].numpy() - s0).max()):.1f}" for i in idx[1:]))
'@ | Set-Content check_frames.py -Encoding ASCII

python check_frames.py "$HOME\rebot-arm-dli-isaacsim\datasets\so101_vials_smoke_test" 0
```

| Result | Meaning |
|---|---|
| `front` and `external` values vary between checkpoints (field test, window open: front 28–40, external 5.6–6.8) | Camera frames are recorded correctly |
| `front` and `external` stay below about 2 while `state` changes by 20 or more (field test, headless: 1.3–1.5) | Frames are frozen: delete the dataset and record with the Isaac Sim window open |

## 9. Train an ACT policy

This 60-step run checks the workflow end to end. Quote the arguments that contain `$HOME` so PowerShell expands them; `~` is not expanded on Windows.

Before you train:

- **Install the `training` extra** (it adds `accelerate`). Step 4.2 now includes it; Seeed's original install command does not. If you installed LeRobot earlier, run `uv pip install -e ".\lerobot[dataset,viz,training,feetech,hardware]"` from inside `rebot_lerobot`.
- **Use a dataset recorded with the window open.** To test training before recording with the leader arm, change both `so101_vials_front_side` values in the command to `so101_vials_smoke_test` from Section 8.
- **`--output_dir` must not exist yet.** Before running again, delete it or choose a new folder name.

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
lerobot-train `
  --policy.type=act `
  --policy.push_to_hub=false `
  --dataset.repo_id=local/so101_vials_front_side `
  "--dataset.root=$HOME\rebot-arm-dli-isaacsim\datasets\so101_vials_front_side" `
  "--output_dir=$HOME\rebot_lerobot\outputs\train\act_so101" `
  --steps=60 --batch_size=4 --num_workers=2
```

### 9.1 Train on the GPU (RTX 50-series laptops)

On Windows, `uv pip install` puts the CPU-only PyTorch from PyPI into the venv, so training runs on the CPU (`Using default cpu, this will be slow`). That is fine for the 60-step check; for real training, install a CUDA build of PyTorch into the same venv. This does not touch Isaac Sim, which has its own Python.

**Which build.** The RTX 5060 Laptop GPU is a Blackwell card (compute capability 12.0), so it needs a CUDA 12.8 or newer PyTorch build. Windows CUDA builds of current PyTorch are CUDA 13.x only. On the [`cu132` index](https://download.pytorch.org/whl/cu132/torch/), torch goes up to 2.15.0, but [torchvision](https://download.pytorch.org/whl/cu132/torchvision/) only up to 0.29.1, and LeRobot requires torchvision below 0.30. The matching pair is **torch 2.14.1 + torchvision 0.29.1 from `cu132`**. (The older `cu128` builds stop at PyTorch 2.11 and do not fit this LeRobot.)

**Driver.** CUDA 13.x builds need NVIDIA driver 580 or newer; the field-test laptop's 592.01 meets that. The recommended driver is 595.97: Isaac Sim 6.1 was tested on it, and it belongs to the same driver branch as CUDA 13.2. `nvidia-smi` shows your driver and, top right, the newest CUDA version it supports.

**Install and check** (with the LeRobot venv active):

```powershell
nvidia-smi
cd $HOME\rebot_lerobot
& .\.venv\Scripts\Activate.ps1
uv pip install "torch==2.14.1" "torchvision==0.29.1" --index-url https://download.pytorch.org/whl/cu132 --reinstall-package torch --reinstall-package torchvision
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available(), torch.cuda.get_device_name(0), torch.cuda.get_device_capability(0))"
```

Expected: `2.14.1+cu132 13.2 True NVIDIA GeForce RTX 5060 Laptop GPU (12, 0)`. Re-check this line after any later `uv pip install -e ".\lerobot[...]"`, in case the CPU build comes back.

**Train on the GPU.** Add `--policy.device=cuda` and `--policy.use_amp=true` (mixed precision, which saves memory on an 8 GB card). Close Isaac Sim first: both share the same 8 GB.

```powershell
lerobot-train `
  --policy.type=act `
  --policy.device=cuda `
  --policy.use_amp=true `
  --policy.push_to_hub=false `
  --dataset.repo_id=local/so101_vials_front_side `
  "--dataset.root=$HOME\rebot-arm-dli-isaacsim\datasets\so101_vials_front_side" `
  "--output_dir=$HOME\rebot_lerobot\outputs\train\act_so101_gpu" `
  --steps=60 --batch_size=8 --num_workers=4
```

The log should no longer say `Using default cpu`, and each step should be much faster than on the CPU. Then raise `--steps` for real training (LeRobot's default is 100,000; checkpoints are saved every `--save_freq` steps, default 20,000) and use a new `--output_dir`. If you see `CUDA out of memory`, use `--batch_size=4`. To watch GPU memory, run `nvidia-smi -l 2` in a second window.

## 10. Lighter rendering (known issue)

The scene uses Path Tracing by default. On GPUs near the 12 GB limit, launch with one viewport and the Real-Time renderer (lighter load, slightly noisier image):

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101.bat --no-start-bridge --no-recording --single-viewport --realtime-renderer
```

## 11. Run a trained policy in Isaac Sim

Seeed's project has no mode for running a trained policy, so this guide adds one: three scripts and a launcher in `so101_policy_eval.zip`, provided with this guide. Isaac Sim sends the robot state and both camera images to the policy 30 times per simulated second; the policy sends back actions in the same format the leader arm uses. The original project files are not changed.

| Process | Runs in | Script | Talks over |
|---|---|---|---|
| Simulator (terminal 1) | Isaac Sim Python | `run_so101_policy.bat` → `scripts\so101_policy_sim.py` | Sends observations on TCP 5016; receives actions on UDP 5015 |
| Policy (terminal 2) | LeRobot venv | `scripts\so101_policy_client.py` | Receives observations on TCP 5016; sends actions on UDP 5015 |

### 11.1 Add the scripts (once)

Save `so101_policy_eval.zip` to Downloads, then:

```powershell
Expand-Archive -Path "$HOME\Downloads\so101_policy_eval.zip" -DestinationPath "$HOME\rebot-arm-dli-isaacsim" -Force
cd $HOME\rebot-arm-dli-isaacsim
Get-ChildItem run_so101_policy.bat, scripts\so101_policy_sim.py, scripts\so101_policy_client.py, scripts\so101_obs_link.py | Unblock-File
Get-ChildItem run_so101_policy.bat, scripts\so101_policy_*.py, scripts\so101_obs_link.py | Select-Object Name
```

Expected: four file names. `Unblock-File` stops Windows treating the downloaded files as untrusted.

### 11.2 Start the simulator (terminal 1)

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101_policy.bat --single-viewport --realtime-renderer
```

Wait for `[policy-sim] Waiting for the policy client on tcp://127.0.0.1:5016`. The launcher always adds `--no-start-bridge` and `--no-recording`, and refuses `--headless` (frozen cameras, see Section 8). Add `--no-dr` for a fixed vial layout.

### 11.3 Start the policy (terminal 2)

Point the client at the newest numbered checkpoint. Use the numbered folder, not `last`: on Windows the `last` shortcut is often missing (see Troubleshooting).

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
cd $HOME\rebot-arm-dli-isaacsim
$run = "$HOME\rebot_lerobot\outputs\train\act_gpu_test"
$ckpt = Get-ChildItem "$run\checkpoints" -Directory | Where-Object Name -match '^\d+$' | Sort-Object Name | Select-Object -Last 1
$policy = Join-Path $ckpt.FullName "pretrained_model"
python scripts\so101_policy_client.py --policy-path $policy
```

Change `$run` to your own training output folder. The client uses the GPU when PyTorch can see it (step 9.1), otherwise the CPU; force one with `--device cuda` or `--device cpu`.

It is working when:

- terminal 1 prints `[policy-obs] Policy client connected`, then `[teleop:LIVE]` status lines;
- terminal 2 prints `[policy] Loaded act ... on cuda`, `[policy] Episode 1 started`, then one line per second: `ep=1 t=...s in_rack=0/3 success=False action=[...] infer=...ms`;
- the arm moves in the Isaac Sim viewport.

### 11.4 Watch and evaluate

- **Watch the arm** in the viewport (Appendix A). For the camera the policy sees, choose **Perspective → External**, and switch back before moving the view.
- **Press R** in the viewport to reset and randomise the vials. Terminal 2 prints `Episode N started: policy state reset`, and the policy starts the task again.
- **Read the score:** `in_rack` counts vials in the rack; `success=True` means all three are placed.
- **Timed trials:** add `--max-seconds 30` to the client; it stops sending actions 30 simulated seconds into each episode, and the arm holds still until you press R.
- **Stop:** Ctrl+C in terminal 2 (the arm holds its last position), then close the Isaac Sim window.

Set expectations: the 60-step test policy will barely move or will move aimlessly. Useful behaviour needs a policy trained on many leader-arm demonstrations (Section 6) for tens of thousands of steps (step 9.1).

## 12. What this setup can do: collection, training and deployment

All four workflows are possible with this installation, but only the two that use Isaac Sim come from Seeed's project. The two real-arm workflows use LeRobot's own tools (`lerobot-record`, `lerobot-rollout`), which are already installed with step 4.2. A policy only works on the kind of images it was trained on: train on simulator images to run in the simulator, and on real camera images to run on the real arm.

| Workflow | Supported? | Tool | Images in the data | Status on the field-test laptop |
|---|---|---|---|---|
| A. Real leader + Isaac Sim → train | Yes (Seeed's main purpose) | `run_so101.bat` + `lerobot-train` | Simulator cameras | Recording, saving and training verified with the mock leader; real leader not yet tested |
| B. Real leader + real follower → train | Yes, two ways (12.2) | `lerobot-record` (real cameras), or `run_so101.bat --follower-port` (simulator cameras) | Real cameras, or simulator cameras | Flags checked against LeRobot 0.7.1; not yet run with hardware |
| C. Trained model → Isaac Sim | Yes (this guide's Section 11) | `run_so101_policy.bat` + `so101_policy_client.py` | Needs a model trained on A | Policy side tested with a stand-in for Isaac Sim; Isaac Sim side not yet run |
| D. Trained model → real follower | Yes | `lerobot-rollout` | Needs a model trained on real-camera data (B, real cameras) | Flags checked against LeRobot 0.7.1; not yet run with hardware |

### 12.1 A: real leader + Isaac Sim, then train

- **Hardware:** SO-101 leader arm with its power supply and USB cable; Windows 11 PC with an NVIDIA RTX GPU (8 GB works with the lighter flags; 12 GB or more recommended).
- **Software:** Sections 1–4 of this guide, including step 4.7 and the `feetech` extra in step 4.2.
- **Steps:** calibrate the leader (Section 5); record with the window open (Section 6): `.\run_so101.bat --leader-port COM4 --no-follower --single-viewport --realtime-renderer`, then **S** to start and stop each episode, **C** to discard, **R** to reset; check frames (step 8.1); train (Section 9, GPU step 9.1).
- **Data:** state = simulated joints, action = leader joints, images = simulator wrist (`front`) and overhead (`external`) cameras, 640×480 at 30 FPS.

### 12.2 B: real leader + real follower, then train

**B1. Real-camera dataset (for deploying on the real arm).** This is plain LeRobot; Isaac Sim is not involved.

- **Hardware:** leader and follower arms, each with power supply and USB cable; two USB cameras: one on the follower's wrist and one overhead looking down at the work area, matching the simulator's `front` and `external` views; the vials and rack.
- **Software:** step 4.2 with the `feetech` and `hardware` extras; both arms calibrated (Section 5).
- **Find the camera numbers:** `lerobot-find-cameras opencv` (saves a test picture from each camera).
- **Record** (replace the COM ports and camera numbers):

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
lerobot-record `
  --robot.type=so101_follower --robot.port=COM3 --robot.id=so101_follower `
  --robot.cameras="{front: {type: opencv, index_or_path: 0, width: 640, height: 480, fps: 30}, external: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30}}" `
  --teleop.type=so101_leader --teleop.port=COM4 --teleop.id=so101_leader `
  --dataset.repo_id=local/so101_vials_real `
  "--dataset.root=$HOME\rebot_lerobot\datasets\so101_vials_real" `
  --dataset.single_task="Put the three vials into the vial rack" `
  --dataset.num_episodes=20 --dataset.episode_time_s=30 --dataset.reset_time_s=15 `
  --dataset.push_to_hub=false --display_data=true
```

Then train as in Section 9 with `--dataset.repo_id=local/so101_vials_real` and that `--dataset.root`. Naming the cameras `front` and `external` keeps the same feature names as the simulator data.

**B2. Real follower linked to the simulator.** `.\run_so101.bat --leader-port COM4 --follower-port COM3 --single-viewport --realtime-renderer` moves the real follower and mirrors its measured joints in the simulator. The recorded dataset still uses the simulator's cameras, so it belongs with workflow A, not with B1. Start both arms in similar poses.

### 12.3 C: trained model in Isaac Sim

- **Needs:** a model trained on workflow A data; Isaac Sim; the GPU PyTorch build (step 9.1) for fast inference.
- **Steps:** Section 11.

### 12.4 D: trained model on the real follower

- **Needs:** a model trained on real-camera data (B1); the follower arm, calibrated; the same two cameras in the same positions as during recording; a clear workspace and a hand ready on the follower's power switch.
- **Run** (find the checkpoint as in step 11.3):

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
lerobot-rollout `
  --strategy.type=base `
  "--policy.path=$policy" `
  --robot.type=so101_follower --robot.port=COM3 --robot.id=so101_follower `
  --robot.cameras="{front: {type: opencv, index_or_path: 0, width: 640, height: 480, fps: 30}, external: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30}}" `
  --robot.max_relative_target=10 `
  --task="Put the three vials into the vial rack" --duration=60 --device=cuda
```

`--robot.max_relative_target` caps how far each joint may move in one step, which limits sudden jumps; start low and raise it once the motion looks safe. A model trained only on simulator images (A) is not expected to work on the real arm, because real camera pictures look different; train on real data, or on real and simulator data together.

## 13. Merge simulator and real-arm datasets

A simulator dataset from Section 6 and a real-arm dataset from MakerMods Lab can be merged into one LeRobot dataset with `lerobot-edit-dataset`, after two fixes. LeRobot only merges datasets with the same frame rate, the same `robot_type`, the same features (names, shapes) and the same video codec.

| Check | Simulator (Seeed) | Real arm (MakerMods Lab, LeRobot 0.6.2) | Action |
| --- | --- | --- | --- |
| Frame rate | 30 FPS | 30 FPS by default | Keep 30 |
| `robot_type` | `so101_follower` | `so_follower` | Set the simulator copy to `so_follower` (step 13.2) |
| Camera features | `observation.images.front` (wrist), `observation.images.external` (overhead), 480×640 | Whatever you name the cameras | Name them `front` and `external` when recording (13.1) |
| Video codec | H.264 | H.264 (MakerMods Lab's recording setting) | Re-encode only if `check_merge.py` reports a mismatch (13.3) |
| Joint names | `shoulder_pan.pos` … `gripper.pos` | Same | None |
| Joint units | See 13.6 | Degrees (LeRobot default) | Check before training (13.6) |

### 13.1 Record the real dataset in MakerMods Lab

- In camera setup, choose a custom name and call the wrist camera `front` and the overhead camera `external`, at 640×480 and 30 FPS, placed like the simulator's cameras.
- Use the same task text as the simulator: `Put the three vials into the vial rack`.
- MakerMods Lab saves datasets under `%USERPROFILE%\.cache\huggingface\lerobot\<repo id>`. Note the repo id you used.

### 13.2 Copy both datasets and align `robot_type`

Work on copies so the originals stay untouched. Replace `<real repo id>` with yours.

```powershell
& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1
cd $HOME\rebot_lerobot
$work = "$HOME/rebot_lerobot/datasets/merge_work"
New-Item -ItemType Directory -Force $work | Out-Null
Copy-Item -Recurse "$HOME\rebot-arm-dli-isaacsim\datasets\so101_vials_front_side" "$work/sim"
Copy-Item -Recurse "$HOME\.cache\huggingface\lerobot\<real repo id>" "$work/real"
python -c "import json,sys; p=sys.argv[1]; d=json.load(open(p,encoding='utf-8')); d['robot_type']='so_follower'; json.dump(d,open(p,'w',encoding='utf-8'),indent=4,ensure_ascii=False); print('robot_type set to', d['robot_type'])" "$work/sim/meta/info.json"
```

### 13.3 Check the two datasets

Create the checker once, then run it. It prints each dataset's settings and joint ranges, and ends with `READY TO MERGE` or a list of mismatches.

```powershell
cd $HOME\rebot_lerobot
@'
"""Compare LeRobot datasets before merging: fps, robot_type, features, video codec, joint ranges."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from lerobot.datasets.feature_utils import features_equal_for_merge

roots = [Path(p).resolve() for p in sys.argv[1:]]
infos = [json.loads((r / "meta" / "info.json").read_text(encoding="utf-8")) for r in roots]
for root, info in zip(roots, infos):
    feats = info["features"]
    cams = {k: (tuple(v["shape"]), v.get("info", {}).get("video.codec")) for k, v in feats.items() if v["dtype"] == "video"}
    print(f"\n{root.name}: version={info['codebase_version']} fps={info['fps']} robot_type={info['robot_type']} "
          f"episodes={info['total_episodes']} frames={info['total_frames']}")
    print(f"  cameras: {cams}")
    data = pd.concat([pd.read_parquet(p) for p in sorted((root / "data").rglob("*.parquet"))])
    names = feats["action"]["names"]
    for col in ("observation.state", "action"):
        values = np.stack(data[col].to_numpy())
        ranges = ", ".join(f"{n.removesuffix('.pos')}=[{lo:.0f},{hi:.0f}]" for n, lo, hi in zip(names, values.min(0), values.max(0)))
        print(f"  {col} range: {ranges}")

base_root, base = roots[0], infos[0]
problems = 0
for root, info in zip(roots[1:], infos[1:]):
    if info["fps"] != base["fps"]:
        problems += 1; print(f"\nMISMATCH fps: {base_root.name}={base['fps']} {root.name}={info['fps']}")
    if info["robot_type"] != base["robot_type"]:
        problems += 1; print(f"\nMISMATCH robot_type: {base_root.name}={base['robot_type']} {root.name}={info['robot_type']}")
    a, b = base["features"], info["features"]
    if set(a) != set(b):
        problems += 1; print(f"\nMISMATCH feature names: only in {base_root.name}: {sorted(set(a) - set(b))}; only in {root.name}: {sorted(set(b) - set(a))}")
    for key in sorted(set(a) & set(b)):
        if not features_equal_for_merge({key: a[key]}, {key: b[key]}):
            problems += 1
            ca, cb = a[key].get("info", {}).get("video.codec"), b[key].get("info", {}).get("video.codec")
            detail = f"codec {ca} vs {cb}" if ca != cb else f"{a[key]} vs {b[key]}"
            print(f"\nMISMATCH {key}: {detail}")
print("\nREADY TO MERGE" if problems == 0 else f"\n{problems} mismatch(es) to fix before merging")
'@ | Set-Content check_merge.py -Encoding ASCII

python check_merge.py "$work/sim" "$work/real"
```

If it reports a codec mismatch (for example `h264 vs av1`), re-encode the real copy to H.264 and use `real_h264` from then on:

```powershell
lerobot-edit-dataset --repo_id local/real "--root=$work/real" --new_repo_id local/real_h264 "--new_root=$work/real_h264" --operation.type reencode_videos --operation.rgb_encoder.vcodec h264
```

### 13.4 Merge

```powershell
lerobot-edit-dataset `
  --new_repo_id local/so101_vials_sim_real `
  "--new_root=$HOME/rebot_lerobot/datasets/so101_vials_sim_real" `
  --operation.type merge `
  "--operation.repo_ids=['local/sim', 'local/real']" `
  "--operation.roots=['$work/sim', '$work/real']"
```

It worked when the log ends with `Merged dataset saved to ...`. Simulator episodes come first, then the real ones. The forward slashes in the paths are intentional: they avoid escaping problems inside the list.

### 13.5 Verify and train

```powershell
python check_merge.py "$HOME/rebot_lerobot/datasets/so101_vials_sim_real"
python check_frames.py "$HOME/rebot_lerobot/datasets/so101_vials_sim_real" 0
```

The first line should show the total episodes and frames of both sources. Then train as in Section 9 with `--dataset.repo_id=local/so101_vials_sim_real` and `"--dataset.root=$HOME\rebot_lerobot\datasets\so101_vials_sim_real"`. Train with real data in the mix if the model will run on the real arm (Section 12.4).

### 13.6 Check the joint units before training on a merged set

LeRobot has reported SO-101 joints in degrees by default since February 2026 (the gripper stays 0–100). That covers both LeRobot 0.7.1 here and MakerMods Lab's 0.6.2. The Seeed simulator, however, converts leader values to simulator joint angles with NVIDIA's mapping, which was written for the older −100…100 units. With a degrees leader, the simulated arm then turns about 1.1× as far at the base, 0.95× at the elbow and wrist flex, and 1.6× at the wrist roll compared with the real leader. The numbers saved in the two datasets stay in the same units, but in simulator episodes they describe a slightly different arm pose from the one in the pictures. Before collecting many episodes, check on the laptop with the real leader:

1. Run `.\run_so101.bat --leader-port COM4 --no-follower --single-viewport --realtime-renderer`.
2. Turn the leader's wrist roll by about 90° and watch the simulated wrist. Matching rotation means the mapping is fine; a much larger rotation (about 145°) confirms the units mismatch, and the simulator mapping should be corrected before mixing data.
3. Compare the joint ranges `check_merge.py` prints for both datasets: similar ranges for the same task are a good sign.

Tested here: a dataset written by LeRobot 0.6.2 the way MakerMods Lab writes it, merged with a simulator dataset from the patched writer using the tools in step 4.2, then loaded and trained for a short ACT run. Not yet run with real MakerMods Lab recordings.

## Linux → Windows command map

| Linux (Seeed guide) | Windows 11 (PowerShell) |
|---|---|
| `sudo apt install -y git-lfs` | `winget install --id Git.Git -e` (LFS included) |
| `sudo apt install -y ffmpeg` | `winget install --id Gyan.FFmpeg -e` |
| `unzip <zip> -d ~/isaacsim` | `tar -xvzf <zip> -C C:\isaacsim` |
| `./post_install.sh` | `.\post_install.bat` |
| `./isaac-sim.compatibility_check.sh` | `.\isaac-sim.compatibility_check.bat` |
| `~/isaacsim/python.sh` | `C:\isaacsim\python.bat` |
| `source .venv/bin/activate` | `.\.venv\Scripts\Activate.ps1` |
| `.venv/bin/python` | `.venv\Scripts\python.exe` |
| `./run_so101.sh <flags>` | `.\run_so101.bat <flags>` |
| `/dev/ttyACM0`, `/dev/ttyUSB0` | `COM3`, `COM4` (from `lerobot-find-port`) |
| `PYTHONPATH=scripts python x.py` | `$env:PYTHONPATH = "scripts"; python x.py` |
| `\` line continuation | `` ` `` (backtick) line continuation |
| `~/path` inside a flag value | `"--flag=$HOME\path"` |
| `du -sh assets/` | `(Get-ChildItem assets -Recurse -File \| Measure-Object Length -Sum).Sum / 1MB` |
| `head -c 8 file.usd` | `[IO.File]::OpenRead(...)` snippet in Section 3 |
| `sudo usermod -aG dialout $USER` | Not needed |

## Troubleshooting

| Symptom on Windows | Fix |
|---|---|
| `LeRobot Python was not found: ...\.venv\bin\python` | Redo step 4.4, or pass `--leader-python $HOME\rebot_lerobot\.venv\Scripts\python.exe` |
| `No /dev/ttyUSB* or /dev/ttyACM* device was detected` | Add `--leader-port COMx` (and `--follower-port COMy` for the real follower) |
| `The current user cannot read or write the serial port: COMx` | Redo step 4.5 |
| `Access is denied` / `could not open port 'COMx'` | Close any other program using the port (Arduino IDE, another LeRobot run, a serial monitor), then replug |
| No COM port in Device Manager | Try another USB cable or port; install the WCH CH340/CH343 USB-serial driver for the servo driver board |
| `JSONDecodeError: Unexpected UTF-8 BOM` | The config was saved with a BOM. Redo step 4.4 with `-Encoding ASCII` |
| `FileNotFoundError` under `\tmp` with `--test-recording` | Redo step 4.6 |
| `Activate.ps1 cannot be loaded because running scripts is disabled` | `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` |
| Missing assets or USD header shows `version` | `git lfs pull` in the project folder |
| `[dataset-error]` | Reinstall with extras: `uv pip install -e ".\lerobot[dataset,viz,training,feetech,hardware]"` |
| Warning that `torchcodec` cannot load FFmpeg, falling back to `pyav` | Harmless: LeRobot decodes video with PyAV instead |
| `[watchdog] Leader data timed out` | Check the leader's USB cable and COM port; allow Python on private networks if Windows Firewall prompts (the bridge uses UDP on 127.0.0.1:5015) |
| Isaac Sim freezes or crashes on launch | Use the 595.97 driver, run `C:\isaacsim\clear_caches.bat`, and try Section 10's lighter rendering flags |
| A `uv pip install` asks for Microsoft C++ Build Tools | `winget install --id Microsoft.VisualStudio.2022.BuildTools -e`, choose the "Desktop development with C++" workload, then retry |
| `TypeError: LeRobotDataset.create() got an unexpected keyword argument 'vcodec'` | Apply step 4.7, delete the dataset folder and its `.<name>_staging` folder, then record again |
| `[watchdog] Leader data timed out` on every status line, and `packets=` rises by only about 1 per line | Path Tracing is too heavy for the GPU. Stop with Ctrl+C and add `--realtime-renderer` (plus `--single-viewport` when the window is open) |
| Dataset viewer shows the joint plots moving but the camera images frozen; `check_frames.py` reports camera changes below 2 | The dataset was recorded with `--headless`. Delete it and record again with the Isaac Sim window open (step 8.1) |
| `ImportError: 'accelerate' is required but not installed` (lerobot-train) | From inside `rebot_lerobot`, with the venv active: `uv pip install -e ".\lerobot[dataset,viz,training,feetech,hardware]"` |
| `OSError: [WinError 1314] A required privilege is not held by the client`, at the end of `lerobot-train` | The checkpoint is saved; only the `checkpoints\last` shortcut failed. Use the numbered checkpoint folder (step 11.3), or turn on Developer Mode (Settings > System > For developers) so Windows allows the shortcut |
| Policy client stays at `Connecting to Isaac Sim` | Start `run_so101_policy.bat` first and wait for its `Waiting for the policy client` line; close any other run that uses port 5016 |
| `[watchdog] Leader data timed out` while a policy runs | The policy client stopped or crashed: check terminal 2. With `--max-seconds`, this is expected after the time limit |
| `ImportError: 'rustypot' is required but not installed` (`lerobot-calibrate`, `lerobot-record` or the leader bridge) | From inside `rebot_lerobot`, with the venv active: `uv pip install -e ".\lerobot[dataset,viz,training,feetech,hardware]"` |

## Appendix A. Moving the view in Isaac Sim

Use mouse-only navigation while the SO-101 project runs: some navigation keys also control the task. Click once inside the 3D viewport first so it has keyboard and mouse focus.

### A.1 Viewport navigation

| Action | Mouse / keys |
|---|---|
| Orbit around a point | Hold **Alt** + drag with the **left** mouse button |
| Pan (slide the view) | Drag with the **middle** mouse button (press the wheel) |
| Zoom in and out | **Scroll wheel**, or hold **Alt** + drag with the **right** mouse button |
| Look around from where you are | Hold the **right** mouse button and move the mouse |
| Zoom to an object | Click the object (for example the robot or the vial rack), then press **F** |
| Fly | Hold the **right** mouse button + **W / A / S / D**, **Q / E** for down and up. Avoid this in the SO-101 scene (A.3) |

### A.2 Switching to fixed views and scene cameras

Click **Perspective** at the top of the viewport, then choose:

- **Top**, **Front** or **Right** for fixed angles.
- A scene camera: `/World/Cameras/External` (overhead, recorded), `/World/Cameras/Side` (reference only, not recorded), or the wrist camera `FrontCamera` under `/World/Robot/link6/UVC32Mount/UVC32Camera` (recorded).
- **Perspective** again to return to the free camera.

To see the camera windows next to the main viewport, launch without `--single-viewport`. On 8 GB GPUs, keep the flag and use this menu instead.

### A.3 Keys the SO-101 project uses

The project reads the keyboard whenever the viewport has focus, so these keys act on the task, not only on the view:

| Key | Leader mode (default) | Keyboard mode (toggle with **Y**) |
|---|---|---|
| **S** | Start or stop recording | Move the gripper backward |
| **R** | Reset the scene and randomise the vials | Same |
| **C** | Cancel the current episode | Tilt the gripper down |
| **W / A / D**, arrows | No effect | Move the gripper forward, left, right, up, down |
| **Q / E** | No effect | Roll the wrist |
| **Z** | No effect | Tilt the gripper up |
| **G** | No effect | Open or close the jaw |
| **B** | No effect | Switch step size (5 / 15 mm) |
| **T** | No effect | Start or stop recording |
| **F** | Not used by the project: safe for framing | Same |

Two rules follow from this:

- **Do not fly with right mouse + W/A/S/D during a session.** **S** starts or stops a recording in leader mode, and in keyboard mode the same keys move the arm.
- **Do not navigate while looking through a recorded camera.** With the viewport set to `External` or `FrontCamera`, orbiting or zooming moves that camera itself, and the recorded footage changes. Switch back to **Perspective** first.

Sources: [Omniverse viewport navigation](https://docs-prod.omniverse.nvidia.com/extensions/latest/ext_core/ext_viewport/navigation.html); key handling in `scripts/so101_teleop.py`; camera paths in the repo README.

## Appendix B. How Seeed's project connects teleoperation to Isaac Sim

The SO-101 scene is driven by `scripts\so101_teleop.py`. The other teleop script, `scripts\leader_teleop.py` (started by `run.sh`), is Seeed's older reBot arm scene and is not needed for the SO-101.

### B.1 Launch chain

```text
PowerShell
  .\run_so101.bat --leader-port COM4 ...
      |  sets ISAACSIM_ROOT (default C:\isaacsim), changes into the project folder
      v
  C:\isaacsim\python.bat  scripts\so101_teleop.py  <your flags>
      |  Isaac Sim's own Python, with Isaac Sim's paths set up
      v
  so101_teleop.py
      +- starts Isaac Sim (SimulationApp)
      +- opens the vial scene, builds the robot and cameras
      +- starts the leader program (LeRobot venv) -----> so101_leader_bridge.py
      |                                                    reads the leader arm on COM4
      |     <---- UDP 127.0.0.1:5015, joint targets at 60 Hz ---+
      +- main loop: receive targets -> move the simulated arm -> render -> record
```

The script cannot start Isaac Sim from an ordinary Python. Run outside `python.bat`, it stops with "Run with the Isaac Sim python.sh or use the project's ./run_so101.sh".

### B.2 What so101_teleop.py does, in order

**1. Read the flags, then start Isaac Sim.** At the top of the file, before Isaac Sim's own modules are imported:

```python
ARGS = _parse_args()
from isaacsim import SimulationApp
simulation_app = SimulationApp({"headless": ARGS.headless or ARGS.test})
```

Creating `SimulationApp` is the moment Isaac Sim starts: the window opens (or not, with `--headless`). Modules such as `isaacsim.core.api` and `omni.*` can only be imported after this line, which is why they appear further down the file.

**2. Lighten the renderer when the window is open.** Seeed's code already does this for 8 GB laptops: it limits the main loop to 30 updates per second, selects the Real-Time renderer, lowers samples and turns off effects (ambient occlusion, bloom, depth of field, motion blur), and sets the viewport resolution to 640×360.

**3. Load the scene and set everything up** (`SO101Teleop.setup()`):

1. **Scene:** opens `scenes\so101_vials_sorting.usda`, first rebuilding it with `build_scene_so101.py` if the file is missing or outdated.
2. **Simulation world:** creates `World(...)` with the physics step from `config\grasp_config_so101.json` (1/120 s).
3. **Robot and vials:** adds the robot (`SingleArticulation`) and the three vials (`SingleRigidPrim`).
4. **Cameras:** sets up `side`, `front` (wrist) and `external` (overhead).
5. **Randomisation:** creates `DomainRandomizer`, which reshuffles the vials on **R**.
6. **Recorder:** creates `EpisodeRecorder` unless `--no-recording` is given. It saves frames, then has the LeRobot environment convert each episode with `dataset_writer_so101.py`.
7. **Gripper control:** builds the kinematics and checks them against the physics (the `[ik] ...` line), which enables keyboard gripper control.
8. **Network:** opens the UDP receiver on 127.0.0.1:5015.
9. **Extra windows:** opens floating camera windows, unless `--single-viewport`.
10. **Leader program:** starts `so101_leader_bridge.py` with the LeRobot environment's Python (named in `config\teleop_config_so101.json`, see step 4.4), unless `--no-start-bridge`.

**4. Main loop** (`run()`), repeated while the window is open:

1. Read the newest joint targets from UDP; if none arrive for 0.5 s, hold the arm still.
2. Read keyboard keys (Y, S, R, T and the others; Appendix A.3).
3. Handle automatic recording, if `--auto-record` is set.
4. Send joint targets to the arm and run the grasp assist.
5. Advance the simulation one step, rendering when needed.
6. Capture a recorded frame when one is due (30 per second).
7. Print the status line once per second.

**5. Shutdown:** waits for pending episodes to save, closes the network connection, stops the leader program, then calls `simulation_app.close()`.

### B.3 Where each part lives

| Purpose | File |
| --- | --- |
| Windows launcher | `run_so101.bat` (added in step 4.3) |
| Isaac Sim app, scene, loop | `scripts\so101_teleop.py` |
| Scene builder | `scripts\build_scene_so101.py` → `scenes\so101_vials_sorting.usda` |
| Leader arm reader (LeRobot environment) | `scripts\so101_leader_bridge.py` |
| UDP packet format and joint mapping | `scripts\so101_protocol.py` |
| Recording and conversion | `scripts\episode_recorder.py`, `scripts\dataset_writer_so101.py` |
| Settings | `config\teleop_config_so101.json`, `config\grasp_config_so101.json`, `config\domain_randomization_so101.json` |

The Section 11 policy runner reuses all of this unchanged: `so101_policy_sim.py` imports `so101_teleop.py`, which starts Isaac Sim the same way, and only adds the observation stream for the policy.

## Appendix C. Adding a new robot arm or humanoid to this setup

To bring a new arm or humanoid into this workflow, rebuild the same layers the SO-101 setup already has (Appendix B), one by one. This appendix was checked against the Isaac Sim 6.1/6.2 import tools and the LeRobot 0.7.1 guides for adding new hardware, the Unitree G1 humanoid and Isaac Teleop.

### C.0 Answer four questions first

| Question | If yes | If no |
|---|---|---|
| Does a robot model exist (URDF, MJCF or USD)? | Import it (C.1) | Build one from CAD (Onshape importer or CAD Converter) and add joints by hand: the biggest single job |
| Is the robot already supported in LeRobot? 0.7.1 includes SO-100/101, Koch, OMX, OpenArm, Reachy2, LeKiwi, HopeJR, Unitree G1, YAM and reBot B601 | Reuse its LeRobot code for the real robot | Write a LeRobot robot plugin (C.6) |
| Is there a leader device: a matching leader arm, exoskeleton or VR? | Reuse or adapt its LeRobot teleoperator | Start with keyboard or gamepad control of the gripper position (needs inverse kinematics) |
| Arm or humanoid? | Arm: C.1–C.7 as written | Humanoid: also read C.8 |

### C.1 Robot model in Isaac Sim

1. **Get the model:** URDF (or Xacro converted to URDF), MJCF, or CAD.
2. **Import it:** in Isaac Sim, **File → Import** and choose the `.urdf` or `.xml`. The importer (`isaacsim.asset.importer.urdf` or `...mjcf`) writes a USD robot. Save it as `assets\<robot>\<robot>.usd` in a new project folder.
3. **Check and fix:**
    - joint limits and axes;
    - collision shapes, using simple shapes rather than full detail;
    - masses and inertias;
    - a fixed base for arms (and for humanoids doing upper-body tasks).
4. **Tune the joint drives** with Isaac Sim's **Gain Tuner** (6.2 also has a Robot Poser and a self-collision detector), so the arm follows targets without shaking or sagging.
5. **Check:** a small script that loads the robot, holds a pose for 30 seconds, then moves each joint to its limits and back. Nothing should drift, explode or pass through itself.

**Needed:** Isaac Sim 6.x and an RTX GPU (12 GB or more for one arm; 16–24 GB for humanoids or several cameras); the URDF or CAD files from the robot's maker.

### C.2 Task scene and cameras

Copy Seeed's pattern:

1. **`scripts\build_scene_<robot>.py`**, modelled on `build_scene_so101.py`. It places the robot, the table or work area, the task objects, the lights, and the cameras: wrist, overhead, and head for humanoids. It writes `scenes\<robot>_<task>.usda`.
2. **Cameras:** decide the recorded set now (for example `front` and `external`), at 640×480 and 30 FPS. Keep the same names, positions and lenses as the real robot's cameras if you will ever mix in real data.
3. **`config\domain_randomization_<robot>.json`:** object spawn ranges and the recording settings (`dataset_root`, `repo_id`, `task_name`, fps, resolution).
4. **Check:** open the scene with the camera menu (Appendix A.2) and confirm each camera sees the work area.

### C.3 Joint mapping between devices

This is the layer that caused the SO-101 units issue (Section 13.6), so define it on purpose.

1. **`scripts\<robot>_protocol.py`**, modelled on `so101_protocol.py`:
    - the simulated joint names, in order;
    - the LeRobot joint names (`<joint>.pos`);
    - **one unit convention.** Choose LeRobot degrees (the default since February 2026) and convert degrees to radians directly. Do not rescale an older −100 to 100 range.
    - gripper or hand mapping (0–100 open, or one value per finger);
    - the UDP packet fields: joint targets, optional follower positions, raw leader values.
2. **Check:** unit tests that a leader at 0°, ±45° and the limits produces the same simulated joint angles.

### C.4 Teleop device and bridge

1. **Choose the device:**

| Device | Best for | LeRobot support (0.7.1) | Notes |
|---|---|---|---|
| Matching leader arm | Arms with the same joint layout | `so_leader`, `koch_leader`, `omx_leader`, `openarm_leader`, `rebot_102_leader` | Most natural demonstrations; mapping is nearly one-to-one |
| Keyboard or gamepad + inverse kinematics | Any arm, no extra hardware | `keyboard`, `keyboard_ee`, `gamepad` | Copy `so101_teleop.py`'s IK code; slower, step-wise demonstrations |
| Phone | Quick end-effector control | `phone` | Position only, lower precision |
| VR controllers or hand tracking (Isaac Teleop) | Arms and humanoids, dexterous hands | Example in LeRobot's repo (`examples/isaac_teleop_to_so101`) | Needs a headset and NVIDIA CloudXR; the `isaacteleop` package is Linux only |
| Exoskeleton (Homunculus) | Humanoid whole-body, HopeJR | `homunculus` | Open-source hardware build |

2. **`scripts\<robot>_leader_bridge.py`**, modelled on `so101_leader_bridge.py`:
    - reads the device through its LeRobot teleoperator class;
    - optionally drives the real follower;
    - sends packets over UDP to Isaac Sim at 60 Hz;
    - keeps a `--mock` mode with a scripted motion for testing without hardware.
3. **Check:** mock mode first, then the real device. Watch the simulated robot follow it.

### C.5 Simulator app, recorder and launcher

1. **`scripts\<robot>_teleop.py`:** copy `so101_teleop.py` and change:
    - the robot prim path and joint list;
    - the camera prim paths;
    - the inverse-kinematics chain (for keyboard mode);
    - the grasp assist (gripper link, corridor size), or remove it;
    - the success check (task-specific);
    - the keyboard map.
2. **`scripts\dataset_writer_<robot>.py`** (copy the patched `dataset_writer_so101.py`, step 4.7):
    - joint names and count for `observation.state` and `action`;
    - camera list;
    - `robot_type`, matching what LeRobot's real recorder writes for this robot, so datasets merge later (Section 13).
3. **Configs** `config\teleop_config_<robot>.json` and `config\grasp_config_<robot>.json`: UDP port, LeRobot venv Python path, physics step.
4. **`run_<robot>.bat`:** a copy of `run_so101.bat` that points to the new script.
5. **Check, step by step** (same ladder as SO-101 Sections 8–9):
    1. `--headless --test` (no recording);
    2. a window-open `--auto-record 2` smoke test;
    3. `check_frames.py`;
    4. `lerobot-dataset-viz`;
    5. a 60-step `lerobot-train`.

### C.6 Real robot in LeRobot (only if you will use the real robot)

LeRobot's "Bring Your Own Hardware" guide describes the steps:

1. **Choose the motor driver:** Feetech, Dynamixel, Damiao or RobStride over CAN, or your own.
2. **Write the robot class** (a subclass of `Robot`):
    - `observation_features` and `action_features`, using the same names as the simulator dataset;
    - `connect`/`disconnect`, `calibrate`/`configure`;
    - `get_observation` (joints and cameras), `send_action`.
3. **Teleoperator:** use an existing class, or write one the same way.
4. **Package it** as `lerobot_robot_<name>` and `lerobot_teleoperator_<name>`, following the `XConfig`/`X` naming pattern. Install it into the LeRobot venv; `lerobot-calibrate`, `lerobot-record` and `lerobot-rollout` then recognise `--robot.type=<name>`.
5. **Safety:**
    - `max_relative_target` to limit step sizes;
    - torque off on disconnect;
    - an emergency stop or power cut within reach.
6. **Check:** calibrate, teleoperate with `lerobot-teleoperate`, record 2 episodes, then compare its features with a simulator dataset using `check_merge.py` (Section 13.3).

### C.7 Train and run

1. **Collect:**
    - a smoke test first;
    - then about 50 or more consistent demonstrations, varied with domain randomization;
    - check every dataset with `check_frames.py`.
2. **Train:**
    - start with ACT (8–16 GB GPU);
    - try Diffusion or SmolVLA next;
    - larger VLAs (π0.5, GR00T) need a 24–80 GB GPU or a cloud machine.
3. **Run in the simulator:** copy the Section 11 kit and change the joint names and camera keys in `so101_policy_sim.py` and `so101_policy_client.py`.
4. **Run on the real robot:** `lerobot-rollout --robot.type=<name> ...` with the same cameras and a cautious `max_relative_target`.

### C.8 Humanoid notes

- **Split upper and lower body.** Teleoperation and imitation learning usually handle the arms, hands and torso. Walking and balance come from a separate controller, usually trained with RL in Isaac Lab or supplied by the maker. LeRobot's Unitree G1 support works this way: it plugs in the GR00T or Holosoma walking controllers, and a whole-body controller called SONIC.
- **Start with a fixed base.** Pin the pelvis in Isaac Sim and do tabletop tasks first. Add walking only once arm teleoperation and training work.
- **Hands:** dexterous hands need retargeting from human hand tracking or gloves to robot fingers. Isaac Teleop includes retargeters, and Isaac Sim 6.2 has a tutorial for setting up a dexterous hand.
- **Size:** 20–50 or more joints, plus head and wrist cameras, mean more GPU memory and more episodes. ACT and Diffusion still work. GR00T N1.7 is designed for humanoids but needs a large GPU to fine-tune.
- **Existing humanoid support:** LeRobot's G1 has teleoperation, training and a MuJoCo simulator. Using Isaac Sim instead means doing C.1–C.5 for the G1.
- **Platform:** much humanoid tooling (Unitree SDK, Isaac Teleop with CloudXR, ROS 2) assumes Linux. Plan an Ubuntu machine, or dual boot, for humanoid work.

### C.9 Resources summary

| Category | Arm | Humanoid |
|---|---|---|
| Compute | RTX GPU, 12–16 GB (8 GB works with the lighter flags) | RTX GPU, 24 GB or more; Ubuntu recommended |
| Robot data | URDF, MJCF or CAD; joint limits; motor specs | Same, plus hand models and a walking controller |
| Teleop hardware | Leader arm, or keyboard/gamepad | VR headset with CloudXR, gloves, or exoskeleton |
| Real robot | Follower arm, 2 USB cameras, emergency stop | Robot, safety gantry or harness, head and wrist cameras |
| Software | Isaac Sim, LeRobot (as installed) | Plus Isaac Lab (walking via RL), Isaac Teleop, the maker's SDK |
| New code | C.1–C.5 (simulator); C.6 if you use the real robot | Same, plus retargeting and walking-controller integration |
| Skills | Python, URDF/USD, basic kinematics | Plus whole-body control and RL |

Sources: [Isaac Sim URDF importer](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/importer_exporter/ext_isaacsim_asset_importer_urdf.html); [Isaac Sim importer tutorials](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/importer_exporter/importer_exporter_tutorials.html); LeRobot 0.7.1 documentation in the installed source (`docs/source/integrate_hardware.mdx`, `unitree_g1.mdx`, `isaac_teleop.mdx`).

## Notes and sources

**Intentional omissions**

- The key map in Appendix A.3 is taken from the project's code (`scripts/so101_teleop.py`); it is the same on Windows and Linux.
- WSL2 is not covered. Native Windows avoids USB pass-through (usbipd) for the arms and GPU display issues for Isaac Sim's GUI.
- Section 11's scripts are this guide's addition, not part of Seeed's project. Their policy side was tested with LeRobot 0.7.1, a trained ACT checkpoint and a stand-in for Isaac Sim; the Isaac Sim side has not yet run on the field-test laptop. Field test (27 Nov 2026): Sections 1–4, 7 and 8 ran on a Windows 11 Home laptop with an RTX 5060 Laptop GPU (8 GB) and Isaac Sim 6.2.0. Calibration and teleoperation with the physical arms (Sections 5–6) and ACT training (Section 9) are not yet verified. The repo fixes come from reading its source (`run_so101.sh`, `so101_teleop.py`, `so101_leader_bridge.py`, `teleop_config_so101.json`); please test Section 8 first on one lab PC before rolling out to learners.

**Sources**

- [Seeed Studio: SO-ARM101 with Isaac Sim (Linux guide)](https://wiki.seeedstudio.com/soarm101_isaac_sim_dli/)
- [Seeed-Projects/rebot-arm-dli-isaacsim](https://github.com/Seeed-Projects/rebot-arm-dli-isaacsim)
- [Seeed-Projects/lerobot](https://github.com/Seeed-Projects/lerobot)
- [Isaac Sim 6.1 requirements](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/installation/requirements.html)
- [Isaac Sim 6.1 quick install](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/installation/quick-install.html)
