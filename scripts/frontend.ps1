$root=Split-Path -Parent $PSScriptRoot
Push-Location "$root\frontend"
try { npm run dev } finally { Pop-Location }
