# backend/setup_ibm_dp_venv.ps1
$ErrorActionPreference = "Stop"

$backendDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$dpVenvDir = Join-Path $backendDir ".venv-ibm-dp"

uv venv --python 3.12 $dpVenvDir
$dpPython = Join-Path $dpVenvDir "Scripts\python.exe"

uv pip install --python $dpPython fastapi uvicorn numpy diffprivlib

Write-Host "Installed diffprivlib into $dpVenvDir"
Write-Host "Run sidecar with:"
Write-Host "  & '$dpVenvDir\Scripts\uvicorn.exe' diffprivlib_sidecar:app --host 127.0.0.1 --port 8001"
