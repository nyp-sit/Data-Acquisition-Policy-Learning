@echo off
REM Green cube task: Seeed SO-101 teleop with the layered green-cube scene.
REM Put this file in C:\Users\cheeh\rebot-arm-dli-isaacsim and run it from there.
REM Extra arguments are passed through, for example:
REM   run_so101_cube.bat --leader-port COM4 --no-follower      (real leader arm)
REM   run_so101_cube.bat --no-start-bridge                     (keyboard only)
cd /d "%~dp0"
call run_so101.bat --single-viewport --realtime-renderer ^
  --scene scenes\so101_green_cube.usda ^
  --grasp-config config\grasp_config_so101_cube.json ^
  --dr-config config\domain_randomization_so101_cube.json ^
  %*
