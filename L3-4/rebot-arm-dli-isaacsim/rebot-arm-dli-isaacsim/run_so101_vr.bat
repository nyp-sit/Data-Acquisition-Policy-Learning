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
