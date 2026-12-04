# SO-ARM101 × Isaac Sim — Installation Guide for Leader-Arm and Quest 3 Teleoperation (Windows 11)

4 Dec 2026 · Wee Chee Hong

## Overview

This guide installs everything a Windows 11 PC needs for the two ways of teleoperating the simulated SO-ARM101 and collecting demonstrations in Isaac Sim:

- **Leader arm:** you move a real SO-101 leader arm, and the simulated arm copies it. Usage: **SO-ARM101 × Isaac Sim — Leader-Arm Teleoperation and Data Collection Guide**.
- **Meta Quest 3:** you move a VR controller, and the simulated arm's gripper follows your hand. Usage: **SO-ARM101 × Isaac Sim — Meta Quest 3 VR Teleoperation Guide**.

It gathers the installation steps of the **SO-ARM101 × Isaac Sim — Windows 11 Setup Guide** (the *main guide*) in one place and adds what the Quest 3 method needs. On a new PC, follow this guide instead of the main guide's Sections 1–4; then go to the guide for your method.

| Section | What it installs | Leader arm | Quest 3 |
|---|---|---|---|
| 1 | Hardware, accounts and downloads (checklist) | Yes | Yes |
| 2 | NVIDIA driver, Git + Git LFS, uv, FFmpeg | Yes | Yes |
| 3 | Isaac Sim 6.1 | Yes | Yes |
| 4 | The SO-ARM101 project and its 3D assets | Yes | Yes |
| 5 | LeRobot venv with the servo and video extras, plus `websockets` | Yes | Yes (`websockets` is for Quest 3) |
| 6 | Five Windows fixes to the project | Yes | Yes (the VR method reuses the same program and dataset writer) |
| 7 | The five Quest 3 files | No | Yes |
| 8 | Quest 3 connection: developer mode and `adb` (USB), or firewall rule (Wi-Fi) | No | Yes |
| 9 | GPU build of PyTorch, for training | Optional | Optional |
| 10 | Check the installation and run the no-hardware tests | Yes | Yes |

All commands are for **PowerShell** (Windows Terminal), run as a normal user unless a step says otherwise.

## Install locations

Isaac Sim gets its own folder. The project and the LeRobot workspace go side by side in your user folder, because the project's config finds the LeRobot Python at `..\rebot_lerobot`.

```text
C:\isaacsim\                                ← Isaac Sim (Section 3). Isaac Sim files only

C:\Users\<you>\                             ← %USERPROFILE%, same as $HOME in PowerShell
├── rebot-arm-dli-isaacsim\                 ← project (Section 4)
│   ├── run_so101.bat                       ← leader-arm launcher (step 6.1)
│   ├── run_so101_vr.bat                    ← Quest 3 launcher (Section 7)
│   ├── check_install.ps1                   ← installation check (Section 10)
│   ├── config\teleop_config_so101.json     ← edited in step 6.2
│   ├── scripts\                            ← so101_leader_bridge.py (6.3), dataset_writer_so101.py (6.5),
│   │   │                                     so101_vr_*.py (Section 7)
│   │   └── vr\so101_vr.html                ← page the Quest Browser opens (Section 7)
│   └── datasets\                           ← recorded episodes
├── rebot_lerobot\                          ← LeRobot workspace (Section 5)
│   ├── lerobot\                            ← Seeed LeRobot source (git clone)
│   ├── .venv\                              ← Python 3.12: LeRobot, PyTorch, websockets
│   └── check_frames.py                     ← dataset frame checker (Section 10)
├── .cache\huggingface\lerobot\calibration\ ← arm calibration files (leader guide Section 3)
└── .so101_vr\                              ← Wi-Fi certificate, created on first --vr-https run

C:\tmp\                                     ← scratch folder for test recordings (step 6.4)
```

Three rules:

- Do not put the project or `rebot_lerobot` inside `C:\isaacsim`, so you can reinstall or upgrade Isaac Sim without losing work.
- Do not install anything into Isaac Sim's Python (no `C:\isaacsim\python.bat -m pip install ...`). LeRobot lives in its own venv; the two talk over UDP on 127.0.0.1.
- Keep `rebot-arm-dli-isaacsim` and `rebot_lerobot` in the same parent folder with those exact names. To use another drive, move both together.

## 1. Resources

### 1.1 For both methods

| Item | Requirement | Notes |
|---|---|---|
| Operating system | Windows 11 64-bit | Isaac Sim 6.1 does not support Windows 10 |
| GPU | NVIDIA RTX, 12 GB or more recommended | 8 GB works (field-tested on an RTX 5060 Laptop GPU) with `--single-viewport --realtime-renderer` on every launch. NVIDIA's own minimum is an RTX 4080 16 GB |
| NVIDIA driver | 595.97 (Isaac Sim 6.1's validated driver) | 580 or newer is needed for the CUDA PyTorch in Section 9 |
| RAM, CPU | 32 GB, 4 cores or more | NVIDIA's minimum for Isaac Sim 6.1 |
| Disk | About 60 GB free on C: | Isaac Sim, shader cache, LeRobot venv, datasets |
| Internet | For the downloads below | Isaac Sim's zip is several GB |
| Accounts | None for the leader method | GitHub is used anonymously (public repos) |

### 1.2 Leader-arm method

| Item | Notes |
|---|---|
| SO-101 leader arm, assembled, with its power supply | Clamp the base to the desk |
| USB **data** cable for the leader | A charge-only cable shows no COM port |
| SO-101 follower arm with power supply and USB cable | Optional: only to mirror the leader on the real follower |
| WCH CH340/CH343 USB-serial driver | Usually installed by Windows automatically; install it only if no COM port appears |

### 1.3 Quest 3 method

| Item | USB mode (recommended in labs) | Wi-Fi mode |
|---|---|---|
| Meta Quest 3 or 3S, updated, both Touch Plus controllers charged | Yes | Yes |
| Phone with the **Meta Horizon** app, paired with the headset | Yes (to turn on developer mode) | Only for headset setup |
| Meta developer account (free) | Yes | No |
| USB-C **data** cable, headset to PC | Yes | No |
| Android platform-tools (`adb`) and, if needed, the Oculus ADB driver | Yes (step 8.2) | No |
| Wi-Fi network where the headset can reach the PC | No | Yes (school and office Wi-Fi often blocks this) |
| Firewall rule for TCP 8443 | No | Yes (step 8.3) |
| OpenSSL | No | Yes: included with Git for Windows (Section 2) |
| Chrome or Edge on the PC | Optional: the page's **Desktop test** mode drives the arm from the keyboard, without a headset | Same |
| Space | About 1 × 1 m, standing or seated, with the PC monitor in view | Same |

### 1.4 Downloads

| Software | Version used | Where it comes from |
|---|---|---|
| Isaac Sim standalone for Windows | 6.1.0 (6.2.0 field-tested) | [Isaac Sim download page](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/download.html) |
| SO-ARM101 project | `main` branch | [Seeed-Projects/rebot-arm-dli-isaacsim](https://github.com/Seeed-Projects/rebot-arm-dli-isaacsim) |
| LeRobot (Seeed fork) | 0.7.1 | [Seeed-Projects/lerobot](https://github.com/Seeed-Projects/lerobot) |
| Git for Windows (includes Git LFS and OpenSSL) | Current | `winget install --id Git.Git -e` |
| uv (installs Python 3.12 and the packages) | Current | `winget install --id astral-sh.uv -e` |
| FFmpeg | Current | `winget install --id Gyan.FFmpeg -e` |
| `websockets` (Python) | 13 or newer (17.4 tested) | `uv pip install` (step 5.2) |
| Android platform-tools (`adb`) | Current | `winget install --id Google.PlatformTools -e` (step 8.2) |
| Oculus ADB driver | Current | [Meta downloads](https://developers.meta.com/horizon/downloads/package/oculus-adb-drivers/) (step 8.2, only if needed) |
| PyTorch with CUDA (optional) | 2.14.1 + torchvision 0.29.1, `cu132` | [PyTorch wheel index](https://download.pytorch.org/whl/cu132/) (Section 9) |

## 2. Prepare Windows

**NVIDIA driver.** Check the installed driver; update it from the NVIDIA app or nvidia.com if it is older than 580 (595.97 recommended):

```powershell
nvidia-smi
```

**Tools.** Install Git (with Git LFS and OpenSSL), uv and FFmpeg, then **close and reopen PowerShell** so the new PATH loads:

```powershell
winget install --id Git.Git -e
winget install --id astral-sh.uv -e
winget install --id Gyan.FFmpeg -e
```

Allow PowerShell to run local scripts such as the venv activation (once per user), and let Git use long paths:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
git config --global core.longpaths true
```

Check:

```powershell
git --version; git lfs version; uv --version; ffmpeg -version | Select-Object -First 1
```

Expected: four version lines. You do not install Python yourself: uv downloads Python 3.12 for the LeRobot venv, and Isaac Sim brings its own.

## 3. Install Isaac Sim

**Installs to:** `C:\isaacsim`.

1. Download **`isaac-sim-standalone-6.1.0-windows-x86_64.zip`** from the [Isaac Sim download page](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/download.html) into Downloads.
2. Extract it and run the post-install script:

```powershell
New-Item -ItemType Directory -Force C:\isaacsim
cd $HOME\Downloads
tar -xvzf "isaac-sim-standalone-6.1.0-windows-x86_64.zip" -C C:\isaacsim
cd C:\isaacsim
.\post_install.bat
```

3. Check compatibility. `PASSED` is expected; on an 8 GB GPU it reports `FAILED` for VRAM only, and Isaac Sim still runs with the lighter flags.

```powershell
.\isaac-sim.compatibility_check.bat
```

4. Launch once to build the shader cache (several minutes; wait until the window has finished loading, then close it):

```powershell
.\isaac-sim.bat
```

5. Check Isaac Sim's Python and version:

```powershell
C:\isaacsim\python.bat -c "import sys; print(sys.version)"
Get-Content C:\isaacsim\VERSION
```

If you installed somewhere else, tell the launchers where:

```powershell
[Environment]::SetEnvironmentVariable("ISAACSIM_ROOT", "D:\isaacsim", "User")
```

## 4. Get the project (Git LFS)

**Installs to:** `%USERPROFILE%\rebot-arm-dli-isaacsim`.

```powershell
cd $HOME
git clone https://github.com/Seeed-Projects/rebot-arm-dli-isaacsim.git
cd rebot-arm-dli-isaacsim
git lfs install
git lfs pull
```

Check the 3D assets arrived (not just LFS pointer files). Expected: about **157 MB**, and **`PXR-USDC`**; if you see `version`, run `git lfs pull` again.

```powershell
"{0:N0} MB" -f ((Get-ChildItem assets -Recurse -File | Measure-Object Length -Sum).Sum / 1MB)
$f = [IO.File]::OpenRead("$PWD\assets\so101\SO-ARM101-USD-NO-CAMERA.usd"); $b = New-Object byte[] 8; [void]$f.Read($b, 0, 8); $f.Close(); [Text.Encoding]::ASCII.GetString($b)
```

## 5. Install LeRobot

### 5.1 Create the venv

**Installs to:** `%USERPROFILE%\rebot_lerobot`, next to the project.

```powershell
New-Item -ItemType Directory -Force $HOME\rebot_lerobot
cd $HOME\rebot_lerobot
git clone https://github.com/Seeed-Projects/lerobot.git
uv venv --python 3.12 .venv
.\.venv\Scripts\Activate.ps1
```

The prompt now starts with `(.venv)`. On Windows the venv's Python is `.venv\Scripts\python.exe`; to activate it later, run `& $HOME\rebot_lerobot\.venv\Scripts\Activate.ps1`.

### 5.2 Install the packages

With the venv active, from inside `rebot_lerobot`:

```powershell
uv pip install -e ".\lerobot[dataset,viz,training,feetech,hardware]"
uv pip install feetech-servo-sdk
uv pip install "websockets>=13"
python -c "import lerobot, rustypot, websockets; print('LeRobot', lerobot.__version__, '| websockets', websockets.__version__)"
```

Expected: `LeRobot 0.7.1 | websockets 17.4` (or newer versions).

| Package | Used by | Why |
|---|---|---|
| `lerobot` with `dataset`, `viz` | Both methods | Dataset writer, `lerobot-dataset-viz` |
| `feetech` extra (adds `rustypot`) | Leader arm | Talks to the SO-101's Feetech servos; without it calibration and the leader bridge fail |
| `hardware` extra | Leader arm (`lerobot-record`) | Keyboard control during real-arm recording |
| `training` extra (adds `accelerate`) | Both methods | `lerobot-train` |
| `feetech-servo-sdk` | Neither, in LeRobot 0.7.1 | Listed by Seeed; kept for compatibility |
| `websockets` | Quest 3 (`so101_vr_bridge.py`) | Serves the VR page and receives the controllers. It is **not** a LeRobot dependency, so it must be installed here |

If `uv pip install` asks for Microsoft C++ Build Tools: `winget install --id Microsoft.VisualStudio.2022.BuildTools -e`, choose **Desktop development with C++**, then retry.

## 6. Apply the Windows fixes to the project

The project was written for Ubuntu. These five changes make it run on Windows; both methods need them, because the Quest 3 launcher reuses the same teleop program, config and dataset writer. Run each block from the project folder:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
```

### 6.1 Add the launcher `run_so101.bat`

```powershell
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

### 6.2 Point the config at the Windows venv Python

```powershell
$cfg = "config\teleop_config_so101.json"
(Get-Content $cfg -Raw).Replace("../rebot_lerobot/.venv/bin/python", "../rebot_lerobot/.venv/Scripts/python.exe") | Set-Content $cfg -Encoding ASCII -NoNewline
Select-String -Path $cfg -Pattern '"python"'
```

Expected: `"python": "../rebot_lerobot/.venv/Scripts/python.exe"`. Keep `-Encoding ASCII`: Windows PowerShell's `UTF8` adds a byte-order mark, which breaks Python's JSON reader.

### 6.3 Skip the Linux serial-permission check

```powershell
$br = "scripts\so101_leader_bridge.py"
(Get-Content $br -Raw) -replace 'if not os\.access\((\w+), os\.R_OK \| os\.W_OK\):', 'if os.name != "nt" and not os.access($1, os.R_OK | os.W_OK):' | Set-Content $br -Encoding ASCII -NoNewline
(Select-String -Path $br -Pattern 'os.name != "nt"').Count
```

Expected: `2`.

### 6.4 Create `C:\tmp`

```powershell
New-Item -ItemType Directory -Force C:\tmp
```

The test-recording mode writes its scratch dataset under `/tmp`, which Windows resolves to `C:\tmp`.

### 6.5 Update the dataset writer for LeRobot 0.7.1

```powershell
$w = "scripts\dataset_writer_so101.py"
$s = Get-Content $w -Raw
$s = $s.Replace("from lerobot.datasets.lerobot_dataset import LeRobotDataset", "from lerobot.datasets.lerobot_dataset import LeRobotDataset`r`nfrom lerobot.configs.video import RGBEncoderConfig")
$s = $s.Replace('vcodec="h264",', 'rgb_encoder=RGBEncoderConfig(vcodec="h264"),')
$s = $s.Replace("dataset = LeRobotDataset(", "dataset = LeRobotDataset.resume(")
Set-Content $w $s -Encoding ASCII -NoNewline
(Select-String -Path $w -Pattern "RGBEncoderConfig|LeRobotDataset\.resume\(").Count
```

Expected: `4`. Without this, every recording ends with `TypeError: ... unexpected keyword argument 'vcodec'` and no dataset is saved (on Linux too).

Steps 6.2, 6.3 and 6.5 edit files tracked by Git. Before a later `git pull`, run `git stash`, pull, then `git stash pop`.

## 7. Add the Quest 3 files (Quest 3 method only)

The Quest 3 method adds five files to the project. Nothing in Isaac Sim or on the headset is installed.

| File | Runs in | Role |
|---|---|---|
| `run_so101_vr.bat` | PowerShell | Launcher: Isaac Sim's Python on `so101_vr_sim.py` |
| `scripts\so101_vr_sim.py` | Isaac Sim Python | VR input, inverse kinematics, VR buttons, status back to the headset, self-test |
| `scripts\so101_vr_bridge.py` | LeRobot venv | Serves the page and WebSocket, turns controller motion into commands for Isaac Sim |
| `scripts\so101_vr_protocol.py` | Both | Shared packet format, frame conversion, clutch, IK solver |
| `scripts\vr\so101_vr.html` | Quest Browser (or Chrome/Edge for desktop test) | WebXR page: controller tracking, haptics, status |

Get them one of two ways:

- **Copy** them from a PC that already has them (USB stick or shared folder), into the same paths under `%USERPROFILE%\rebot-arm-dli-isaacsim`.
- **Create** each one from **Appendix A** of the Quest 3 guide: make the `scripts\vr` folder first, then paste each block into a new file with that exact name (save as UTF-8; for the `.bat`, Windows line endings).

Then unblock and list them:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
New-Item -ItemType Directory -Force scripts\vr | Out-Null
Get-ChildItem run_so101_vr.bat, scripts\so101_vr_*.py, scripts\vr\so101_vr.html | Unblock-File
Get-ChildItem run_so101_vr.bat, scripts\so101_vr_*.py, scripts\vr\so101_vr.html | Select-Object Name, Length
```

Expected: five file names. `Unblock-File` stops Windows treating copied or downloaded files as untrusted.

## 8. Set up the Quest 3 connection (Quest 3 method only)

Choose USB (8.1–8.2) or Wi-Fi (8.3). USB needs no certificate, works on networks that block device-to-device traffic, and has the lowest latency.

### 8.1 Headset (both modes)

1. Update the headset (**Settings → General → Software update**) and the Quest Browser.
2. Pair and charge both controllers.
3. Set up a **stationary** boundary where you can see the PC monitor.

### 8.2 USB mode: developer mode and `adb`

1. **Developer account.** Sign in at the [Meta Horizon developer dashboard](https://developers.meta.com/horizon/) with the headset's Meta account and create or join an organization (any name).
2. **Developer mode.** In the **Meta Horizon** phone app: **Devices →** your headset **→ Headset settings → Developer mode → On**. Restart the headset.
3. **Install `adb`**, then close and reopen PowerShell:

```powershell
winget install --id Google.PlatformTools -e
adb version
```

4. **Connect.** Plug the headset in with the data cable, put it on, and accept **Allow USB debugging?** with **Always allow from this computer**. Then:

```powershell
adb devices
```

Expected: one line ending in `device`. `unauthorized` means the prompt in the headset was not accepted. An empty list: try another cable or port, then install the [Oculus ADB driver](https://developers.meta.com/horizon/downloads/package/oculus-adb-drivers/) (unzip, right-click `usb_driver\android_winusb.inf` → **Install**, replug).

The port forwarding (`adb reverse tcp:8443 tcp:8443`) is done at every session start by the launcher's `--vr-adb` flag; see the Quest 3 guide step 3.2 and Section 5.

### 8.3 Wi-Fi mode: firewall rule

1. Connect the PC and the headset to the same Wi-Fi network, and set it to **Private** on the PC (**Settings → Network & internet → Wi-Fi →** your network **→ Private network**).
2. In **PowerShell as Administrator**:

```powershell
New-NetFirewallRule -DisplayName "SO-101 VR bridge (TCP 8443)" -Direction Inbound -Protocol TCP -LocalPort 8443 -Action Allow -Profile Private
```

3. Nothing else to install. The first `--vr-https` launch creates a self-signed certificate in `%USERPROFILE%\.so101_vr\` with Git for Windows' OpenSSL; the headset warns about it once (Quest 3 guide step 5.2).

## 9. Optional: GPU PyTorch for training

`uv pip install` puts the CPU-only PyTorch into the venv, so `lerobot-train` runs on the CPU. Teleoperation and recording do not need the GPU build; training does, for any real run. For RTX 50-series (Blackwell) GPUs and LeRobot 0.7.1, the matching pair is **torch 2.14.1 + torchvision 0.29.1 from the `cu132` index** (needs driver 580 or newer):

```powershell
cd $HOME\rebot_lerobot
& .\.venv\Scripts\Activate.ps1
uv pip install "torch==2.14.1" "torchvision==0.29.1" --index-url https://download.pytorch.org/whl/cu132 --reinstall-package torch --reinstall-package torchvision
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

Expected: `2.14.1+cu132 13.2 True NVIDIA GeForce ...`. Re-run the check after any later `uv pip install -e ".\lerobot[...]"`, which can bring the CPU build back. Training flags are in main guide step 9.1.

## 10. Check the installation

### 10.1 Installation check script

Create the script once, then run it whenever something seems wrong:

```powershell
cd $HOME\rebot-arm-dli-isaacsim
@'
$isaac = if ($env:ISAACSIM_ROOT) { $env:ISAACSIM_ROOT } else { "C:\isaacsim" }
$proj  = "$HOME\rebot-arm-dli-isaacsim"
$venv  = "$HOME\rebot_lerobot\.venv\Scripts\python.exe"
function Show-Check($name, $ok, $fix) {
  if ($ok) { "OK    $name" } else { "FIX   $name  ->  $fix" }
}
Set-Location $proj
Show-Check "Isaac Sim ($isaac)" (Test-Path "$isaac\python.bat") "Section 3"
Show-Check "Git, Git LFS, uv, FFmpeg on PATH" (@(Get-Command git, git-lfs, uv, ffmpeg -ErrorAction SilentlyContinue).Count -eq 4) "Section 2, then reopen PowerShell"
$f = [IO.File]::OpenRead("$proj\assets\so101\SO-ARM101-USD-NO-CAMERA.usd"); $b = New-Object byte[] 8; [void]$f.Read($b, 0, 8); $f.Close()
Show-Check "Robot model pulled with Git LFS" ([Text.Encoding]::ASCII.GetString($b) -eq "PXR-USDC") "git lfs pull (Section 4)"
Show-Check "LeRobot venv" (Test-Path $venv) "Section 5.1"
& $venv -c "import lerobot, rustypot, websockets, numpy, torch; print('       lerobot', lerobot.__version__, '| websockets', websockets.__version__, '| torch', torch.__version__, '| CUDA', torch.cuda.is_available())"
Show-Check "LeRobot packages (lerobot, rustypot, websockets, torch)" ($LASTEXITCODE -eq 0) "Section 5.2"
Show-Check "run_so101.bat" (Test-Path "$proj\run_so101.bat") "Step 6.1"
Show-Check "Config points at the Windows venv" ((Get-Content "$proj\config\teleop_config_so101.json" -Raw) -match '\.venv/Scripts/python\.exe') "Step 6.2"
Show-Check "Bridge serial check skipped on Windows" ((Select-String -Path "$proj\scripts\so101_leader_bridge.py" -Pattern 'os.name != "nt"').Count -eq 2) "Step 6.3"
Show-Check "C:\tmp" (Test-Path C:\tmp) "Step 6.4"
Show-Check "Dataset writer patched for LeRobot 0.7.1" ((Select-String -Path "$proj\scripts\dataset_writer_so101.py" -Pattern "RGBEncoderConfig|LeRobotDataset\.resume\(").Count -eq 4) "Step 6.5"
$vr = "run_so101_vr.bat", "scripts\so101_vr_sim.py", "scripts\so101_vr_bridge.py", "scripts\so101_vr_protocol.py", "scripts\vr\so101_vr.html"
Show-Check "VR files (Quest 3 method only)" (@($vr | Where-Object { Test-Path "$proj\$_" }).Count -eq 5) "Section 7"
Show-Check "adb (Quest 3 over USB only)" ($null -ne (Get-Command adb -ErrorAction SilentlyContinue)) "Step 8.2"
'@ | Set-Content check_install.ps1 -Encoding ASCII

.\check_install.ps1
```

Output on the field-test laptop (Quest 3 not yet used over USB there, so `adb` is missing):

```text
OK    Isaac Sim (C:\isaacsim)
OK    Git, Git LFS, uv, FFmpeg on PATH
OK    Robot model pulled with Git LFS
OK    LeRobot venv
       lerobot 0.7.1 | websockets 17.4 | torch 2.14.1+cu132 | CUDA True
OK    LeRobot packages (lerobot, rustypot, websockets, torch)
OK    run_so101.bat
OK    Config points at the Windows venv
OK    Bridge serial check skipped on Windows
OK    C:\tmp
OK    Dataset writer patched for LeRobot 0.7.1
OK    VR files (Quest 3 method only)
FIX   adb (Quest 3 over USB only)  ->  Step 8.2
```

Every line should be `OK`, except the lines for a method you do not use. `CUDA False` is fine until you do Section 9.

### 10.2 Create the dataset frame checker

Both usage guides check new datasets with this script. Create it once:

```powershell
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
```

### 10.3 Run the no-hardware tests

These use a scripted leader or a scripted controller, so no arm or headset is needed. Run one at a time.

**Leader-arm method** (about 1–2 minutes):

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101.bat --headless --realtime-renderer --test
```

It passed when the log ends with five lines `[test-PASS] packets`, `joints_finite`, `arm_tracking`, `base_anchored` and `vials_settled`.

**Quest 3 method** (about 1–2 minutes):

```powershell
cd $HOME\rebot-arm-dli-isaacsim
.\run_so101_vr.bat --headless --realtime-renderer --no-dr --vr-selftest 20
```

It passed when the log ends with `[vr-selftest] RESULT: PASS`.

The first launch after installation takes longer while Isaac Sim builds caches. Then run each method's **recording smoke test** with the window open: leader guide step 4.2, and Quest 3 guide step 4.2. They record a short dataset and check it with `check_frames.py`, which the headless tests cannot do (headless camera frames freeze on Windows).

## 11. Keep the installation working

- **Updating the project.** Steps 6.2, 6.3 and 6.5 change tracked files: `git stash`, `git pull`, `git stash pop`. If `stash pop` reports a conflict, take the new upstream file and redo that step. Untracked files (`run_so101.bat`, the Quest 3 files, `check_install.ps1`) are not touched by a pull.
- **Updating LeRobot.** Step 6.5 targets LeRobot 0.7.1's dataset API. After a LeRobot update, run a recording smoke test before collecting real data, and re-check PyTorch's CUDA build (Section 9).
- **Updating Isaac Sim.** Install the new version next to the old one (for example `C:\isaacsim-6.2`), set `ISAACSIM_ROOT` to it, run Section 10.3, and keep the old folder until the tests pass.
- **Another PC.** Copy nothing from `C:\isaacsim` or `.venv`; install them fresh with Sections 2–5. Copy only the Quest 3 files (Section 7), and re-calibrate the arms on the new PC (leader guide Section 3).

## Troubleshooting

| Symptom | Fix |
|---|---|
| `winget` command not found | Install **App Installer** from the Microsoft Store, then reopen PowerShell |
| A tool installed with winget is "not recognized" | Close and reopen PowerShell (the PATH is read at start) |
| `Activate.ps1 cannot be loaded because running scripts is disabled`, or `check_install.ps1` will not run | `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` |
| `.\check_install.ps1 ... is not digitally signed` | The file was copied from another PC: `Unblock-File .\check_install.ps1` |
| Compatibility check `FAILED` on VRAM only | Expected on 8 GB GPUs; use `--single-viewport --realtime-renderer` on every launch |
| Isaac Sim freezes or crashes on launch | Driver 595.97, `C:\isaacsim\clear_caches.bat`, the lighter flags |
| USD header shows `version`, or the scene loads without the robot | `git lfs pull` in the project folder |
| `git clone` fails with `Filename too long` | `git config --global core.longpaths true`, then clone again |
| `uv pip install` asks for Microsoft C++ Build Tools | Install them (step 5.2 note), then retry |
| `ImportError: 'rustypot' is required` or `'accelerate' is required` | From `rebot_lerobot`, venv active: `uv pip install -e ".\lerobot[dataset,viz,training,feetech,hardware]"` |
| `ModuleNotFoundError: No module named 'websockets'` when `run_so101_vr.bat` starts the bridge | `cd $HOME\rebot_lerobot; uv pip install "websockets>=13"` (step 5.2) |
| `LeRobot Python was not found: ...\.venv\bin\python` | Redo step 6.2 |
| `JSONDecodeError: Unexpected UTF-8 BOM` | A config was saved with a byte-order mark; redo step 6.2 with `-Encoding ASCII` |
| `TypeError: ... unexpected keyword argument 'vcodec'` | Redo step 6.5; delete the dataset folder and its `.<name>_staging` folder |
| Warning that `torchcodec` cannot load FFmpeg, falling back to `pyav` | Harmless: LeRobot decodes video with PyAV instead |
| `adb devices` is empty | Data cable, another USB port, developer mode on, accept **Allow USB debugging** in the headset, Oculus ADB driver (step 8.2) |
| `adb devices` shows `unauthorized` | Put on the headset and accept the prompt; tick **Always allow** |
| `New-NetFirewallRule: Access is denied` | Run that command in PowerShell **as Administrator** |
| `torch.cuda.is_available()` is `False` after Section 9 | Driver older than 580, or a later `uv pip install` restored the CPU build: redo Section 9 |

## Notes and sources

**Field-tested versions** (4 Dec 2026, Windows 11 Home laptop with an RTX 5060 Laptop GPU 8 GB, driver 592.01):

| Component | Version |
|---|---|
| Isaac Sim | 6.2.0 |
| LeRobot (Seeed fork) | 0.7.1, Python 3.12 |
| PyTorch | 2.14.1+cu132 (CUDA available) |
| websockets | 17.4 |
| numpy | 2.2.6 |

**What was checked.** The `check_install.ps1` output in step 10.1 is from that laptop. The leader-arm headless test and the Quest 3 self-test passed there (results in the two usage guides, step 4.1), as did both recording smoke tests. The leader-arm workflow with the physical arm is reported working by the lab. Not yet done on that laptop: the Quest 3 USB setup (`adb` is not installed there), Wi-Fi mode, and a session with a real headset. Installation steps 2–6 come from the main guide's field test of 27 Nov 2026; `websockets` was found not to be a LeRobot dependency while writing this guide, so step 5.2 now installs it explicitly.

**Sources**

- [Seeed Studio: SO-ARM101 with Isaac Sim (Linux guide)](https://wiki.seeedstudio.com/soarm101_isaac_sim_dli/)
- [Seeed-Projects/rebot-arm-dli-isaacsim](https://github.com/Seeed-Projects/rebot-arm-dli-isaacsim) and [Seeed-Projects/lerobot](https://github.com/Seeed-Projects/lerobot)
- [Isaac Sim 6.1 requirements](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/installation/requirements.html) and [quick install](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/installation/quick-install.html)
- [LeRobot SO-101 documentation](https://huggingface.co/docs/lerobot/so101)
- [Meta: device setup and developer mode](https://developers.meta.com/horizon/documentation/native/android/mobile-device-setup/) and [Oculus ADB drivers](https://developers.meta.com/horizon/downloads/package/oculus-adb-drivers/)
- [PyTorch CUDA 13.2 wheels](https://download.pytorch.org/whl/cu132/)
- [websockets (Python)](https://websockets.readthedocs.io/)
