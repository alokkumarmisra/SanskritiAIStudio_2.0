$root=Split-Path -Parent $PSScriptRoot
$backend=Start-Process powershell -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File',"$root\scripts\backend.ps1" -PassThru -WindowStyle Hidden
Push-Location "$root\frontend"
try { npm run dev } finally { if ($backend -and -not $backend.HasExited) { Stop-Process -Id $backend.Id -Force }; Pop-Location }
