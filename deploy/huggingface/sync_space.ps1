<#
.SYNOPSIS
Sync TrendLens into a Hugging Face Docker Space repository.

.EXAMPLE
.\deploy\huggingface\sync_space.ps1 -SpaceRepo "https://huggingface.co/spaces/<your-user>/trendlens"
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$SpaceRepo
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$StageDir = Join-Path $env:TEMP ("trendlens-hf-space-" + [guid]::NewGuid().ToString("N"))

try {
    New-Item -ItemType Directory -Force -Path $StageDir | Out-Null

    git clone $SpaceRepo $StageDir
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to clone $SpaceRepo. Make sure you created the Docker Space and configured HF git credentials/token."
    }

    Get-ChildItem $StageDir -Force | Where-Object { $_.Name -ne ".git" } | Remove-Item -Recurse -Force

    Copy-Item (Join-Path $RepoRoot "Dockerfile") $StageDir -Force
    Copy-Item (Join-Path $RepoRoot "requirements.txt") $StageDir -Force
    Copy-Item (Join-Path $RepoRoot "pyproject.toml") $StageDir -Force
    Copy-Item (Join-Path $RepoRoot "LICENSE") $StageDir -Force
    Copy-Item (Join-Path $RepoRoot "app") (Join-Path $StageDir "app") -Recurse -Force
    Copy-Item (Join-Path $RepoRoot "deploy\huggingface\README.md") (Join-Path $StageDir "README.md") -Force

    Get-ChildItem (Join-Path $StageDir "app") -Recurse -Include "__pycache__","*.pyc" | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

    git -C $StageDir add -A
    $changes = git -C $StageDir status --porcelain
    if (-not $changes) {
        Write-Host "Hugging Face Space is already up to date."
        exit 0
    }

    git -C $StageDir commit -m "chore: sync TrendLens app from GitHub"
    git -C $StageDir push
    Write-Host "Synced TrendLens cleanly to $SpaceRepo"
}
finally {
    if (Test-Path $StageDir) {
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $StageDir
    }
}
