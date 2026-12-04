# Lab 1a (Terminal 1): start Isaac Sim 6.2 with the SO101 arms and the code-execution socket
# (127.0.0.1:8226) enabled, so .\lab_1a\tool\sim_exec.py can send programs into the running sim.
#
# Run from your working folder (the folder that contains lab_1a):
#   .\lab_1a\tool\launch_live_sim.ps1 -NumEnvs 2
#   .\lab_1a\tool\launch_live_sim.ps1                       # same thing: 2 arms is the default
#   .\lab_1a\tool\launch_live_sim.ps1 -Empty                # plain Isaac Sim, no SO101 scene
#   .\lab_1a\tool\launch_live_sim.ps1 -IsaacSim D:\isaacsim # Isaac Sim installed elsewhere
#
# Isaac Sim loads lab_1a\tool\so101_startup.py, which builds the scene (so101_scene.py):
# NumEnvs SO101 arms, each holding its rest pose. The lab programs take over while they run.
# Terminal 1 prints "SO101 scene ready" when the arms are there.

param(
    [int]$NumEnvs = 2,
    [string]$IsaacSim = "C:\isaacsim",
    [switch]$Empty
)

$Kit = Join-Path $IsaacSim "kit\kit.exe"
$App = Join-Path $IsaacSim "apps\isaacsim.exp.full.kit"

if (-not (Test-Path $Kit)) {
    Write-Host "Isaac Sim not found: $Kit" -ForegroundColor Red
    Write-Host "Check Step 0 of the lab guide, or pass the right folder: -IsaacSim <Isaac Sim folder>"
    exit 1
}

$env:OMNI_KIT_ACCEPT_EULA = "YES"
$KitArgs = @($App, "--enable", "isaacsim.code_editor.python_server")

if (-not $Empty) {
    $Startup = Join-Path $PSScriptRoot "so101_startup.py"
    $env:SO101_LAB_TOOL = $PSScriptRoot
    $env:SO101_NUM_ENVS = "$NumEnvs"
    $KitArgs += @("--exec", $Startup)
    Write-Host "Starting Isaac Sim 6.2 with $NumEnvs SO101 arms. The first launch on a PC can take 5-10 minutes."
} else {
    Write-Host "Starting Isaac Sim 6.2 (no SO101 scene)."
}

# Run from a neutral folder and come back afterwards, so this terminal stays in your working folder.
Push-Location $env:TEMP
try {
    & $Kit @KitArgs
} finally {
    Pop-Location
}
