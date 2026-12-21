# NOT_TESTED — PowerShell/Windows native execution unavailable in the current Linux sandbox.
# Hermes Capital — read-only environment diagnostic
$ErrorActionPreference = "Stop"

$Tools = @("py", "uv", "node", "npm", "git")

foreach ($Tool in $Tools) {
    $Command = Get-Command $Tool -ErrorAction SilentlyContinue

    if ($null -eq $Command) {
        Write-Host "$Tool : MISSING" -ForegroundColor Yellow
    }
    else {
        Write-Host "$Tool : AVAILABLE" -ForegroundColor Green
    }
}

$Ports = @(8765, 8766, 8767)

foreach ($Port in $Ports) {
    $Listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue

    if ($null -eq $Listener) {
        Write-Host "Port $Port : available" -ForegroundColor Green
    }
    else {
        Write-Host "Port $Port : occupied" -ForegroundColor Yellow
    }
}

Write-Host "No files, services or tasks were modified by this diagnostic."
