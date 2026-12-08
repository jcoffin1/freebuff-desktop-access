param(
    [string]$PythonPath = "python"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Push-Location $root
try {
    & $PythonPath "tools/build_addon.py"
    if ($LASTEXITCODE -ne 0) {
        throw "Add-on build failed with exit code $LASTEXITCODE"
    }
}
finally {
    Pop-Location
}
