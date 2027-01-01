param(
    [string]$Version = "1.0.3"
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $root

$dist = Join-Path $root "dist"
$build = Join-Path $root "build\pyinstaller-windows"
New-Item -ItemType Directory -Force -Path $dist | Out-Null

python -m PyInstaller --noconfirm --clean --onefile --console `
    --name tabflow-suspend --distpath $dist --workpath $build --specpath $build `
    --paths $root main.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$stage = Join-Path $PSScriptRoot "stage"
Remove-Item -Recurse -Force $stage -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path $stage | Out-Null
Copy-Item (Join-Path $dist "tabflow-suspend.exe") $stage
Copy-Item (Join-Path $root "LICENSE") $stage
Copy-Item (Join-Path $root "README.md") $stage

$iscc = @(
    (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
    (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
    $command = Get-Command iscc.exe -ErrorAction SilentlyContinue
    if ($command) { $iscc = $command.Source }
}
if (-not $iscc) { throw "Inno Setup 6 (ISCC.exe) not found" }

try {
    & $iscc "/DAppVersion=$Version" (Join-Path $PSScriptRoot "tabflow-suspend.iss")
    if ($LASTEXITCODE -ne 0) { throw "ISCC failed" }
} finally {
    Remove-Item -Recurse -Force $stage -ErrorAction SilentlyContinue
}

Copy-Item (Join-Path $dist "tabflow-suspend.exe") `
    (Join-Path $dist "tabflow-suspend-$Version-windows-x64.exe") -Force
