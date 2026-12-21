<#
.SYNOPSIS
Build static bundle and sync TrendLens into a Hugging Face Static Space repository.

.EXAMPLE
.\deploy\huggingface\sync_space.ps1 -SpaceRepo "https://huggingface.co/spaces/<your-user>/trendlens"
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$SpaceRepo
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}
$StageDir = Join-Path $env:TEMP ("trendlens-hf-space-" + [guid]::NewGuid().ToString("N"))
$BuildDir = Join-Path $env:TEMP ("trendlens-static-" + [guid]::NewGuid().ToString("N"))

try {
    & $PythonExe (Join-Path $RepoRoot "tools\build_static.py") --out $BuildDir
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to build static bundle."
    }

    New-Item -ItemType Directory -Force -Path $StageDir | Out-Null
    git clone $SpaceRepo $StageDir
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to clone $SpaceRepo. Make sure the Static Space exists and HF git credentials are configured."
    }

    Get-ChildItem $StageDir -Force | Where-Object { $_.Name -ne ".git" } | Remove-Item -Recurse -Force

    Copy-Item (Join-Path $BuildDir "*") $StageDir -Recurse -Force
    Copy-Item (Join-Path $RepoRoot "LICENSE") $StageDir -Force
    Copy-Item (Join-Path $RepoRoot "deploy\huggingface\README.md") (Join-Path $StageDir "README.md") -Force

    git -C $StageDir add -A
    $changes = git -C $StageDir status --porcelain
    if (-not $changes) {
        Write-Host "Hugging Face Space is already up to date."
        exit 0
    }

    git -C $StageDir commit -m "chore: sync TrendLens static interactive demo"
    git -C $StageDir push
    Write-Host "Synced TrendLens static demo to $SpaceRepo"
}
finally {
    if (Test-Path $StageDir) { Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $StageDir }
    if (Test-Path $BuildDir) { Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $BuildDir }
}
