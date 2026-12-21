param([switch]$SkipInstall)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path "$root\backend\.venv\Scripts\python.exe")) { python -m venv "$root\backend\.venv" }
if (-not $SkipInstall) { & "$root\backend\.venv\Scripts\python.exe" -m pip install -r "$root\backend\requirements.txt"; Push-Location "$root\frontend"; npm install; Pop-Location }
Write-Host 'Setup complete. No AI models were downloaded.'
