param(
    [ValidateSet("auto", "mcp", "direct")]
    [string]$Mode = "auto",
    [int]$Port = 8765
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$venvDir = Join-Path $root ".venv"
$pythonExe = Join-Path $venvDir "Scripts\python.exe"

if (!(Test-Path -LiteralPath $pythonExe)) {
    Write-Host "Creating virtual environment..."
    python -m venv $venvDir
}

Write-Host "Installing dependencies..."
& $pythonExe -m pip install -U pip | Out-Null
& $pythonExe -m pip install -r (Join-Path $root "requirements.txt") | Out-Null

$env:FILEBRAIN_BACKEND = $Mode
Write-Host "Starting demo at http://127.0.0.1:$Port (mode=$Mode)"
& $pythonExe (Join-Path $root "cli.py") serve --port $Port --mode $Mode
