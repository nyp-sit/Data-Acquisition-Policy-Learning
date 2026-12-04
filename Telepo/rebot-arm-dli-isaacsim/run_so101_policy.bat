@echo off
rem Run the SO-101 vials scene as a closed-loop environment for a trained policy.
rem Start this first, then run scripts\so101_policy_client.py in the LeRobot venv.
setlocal
if not defined ISAACSIM_ROOT set "ISAACSIM_ROOT=C:\isaacsim"
set "PYTHONUNBUFFERED=1"
if not exist "%ISAACSIM_ROOT%\python.bat" (
  echo [error] Isaac Sim Python was not found: %ISAACSIM_ROOT%\python.bat
  echo [hint] Set ISAACSIM_ROOT to your Isaac Sim folder
  exit /b 1
)
cd /d "%~dp0"
call "%ISAACSIM_ROOT%\python.bat" "%~dp0scripts\so101_policy_sim.py" %*
exit /b %ERRORLEVEL%
