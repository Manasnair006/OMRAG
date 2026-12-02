# Usage:  .\scripts\setup_offline.ps1 prepare   (ONLINE PC)   |   .\scripts\setup_offline.ps1 install   (OFFLINE PC)
param([string]$Mode = "install")
Set-Location (Join-Path $PSScriptRoot "..")
if ($Mode -eq "prepare") {
  python -m pip download -r requirements.txt -d wheelhouse
  Write-Host "Wheelhouse ready. Also download the models (see README) and copy backend, wheelhouse and models_store to the offline PC."
} else {
  python -m venv .venv
  & .\.venv\Scripts\python.exe -m pip install --no-index --find-links wheelhouse -r requirements.txt
  if (-not (Test-Path .env)) { Copy-Item .env.example .env }
  New-Item -ItemType Directory -Force data, models_store | Out-Null
  $ok = $true
  foreach ($p in "models_store\bge-small-en-v1.5","models_store\faster-whisper-base","models_store\clip-vit-b-32.pt") {
    if (Test-Path $p) { Write-Host "OK      $p" } else { Write-Host "MISSING $p"; $ok = $false }
  }
  if (Get-Command ffmpeg -ErrorAction SilentlyContinue) { Write-Host "OK      ffmpeg" } else { Write-Host "MISSING ffmpeg (needed for audio)"; $ok = $false }
  if ($ok) { Write-Host "Setup complete. Run: .\.venv\Scripts\python.exe -m app.run" } else { Write-Host "Setup finished with missing items above." }
}
