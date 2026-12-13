# SPDX-License-Identifier: GPL-3.0-only
# Build a local Windows executable. Does not open USB, flash or publish.
param([Parameter(Mandatory=$true)][string]$Client)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$win = Join-Path $root 'windows'
$oldPath = $env:PYTHONPATH
$env:PYTHONPATH = if ($oldPath) { "$win;$oldPath" } else { $win }
$clientPath = (Resolve-Path -LiteralPath $Client).Path
Push-Location $root
try {
    New-Item -ItemType Directory -Force -Path build | Out-Null
    python tools/stage.py --client $clientPath
    if ($LASTEXITCODE) { throw 'Invalid build inputs' }
    python -m unittest discover -s windows -v
    if ($LASTEXITCODE) { throw 'Installer tests failed' }
    python -m PyInstaller --noconfirm --onefile --windowed --name BoopAndChat --workpath build/pack --specpath build --distpath dist --collect-all esptool --copy-metadata esptool --add-data "$win/demo.bin;." --add-data "$win/layout.bin;." --add-data "$win/official;official" windows/setup_app.py
    if ($LASTEXITCODE) { throw 'Packaging failed' }
    $exe = (Resolve-Path dist/BoopAndChat.exe).Path
    $test = Start-Process -FilePath $exe -ArgumentList '--self-test' -WindowStyle Hidden -Wait -PassThru
    if ($test.ExitCode) { throw 'Packaged offline check failed' }
    Copy-Item windows/CONNECT.txt dist/START-HERE.txt
    Copy-Item windows/USB-TEST.txt dist/
    New-Item -ItemType Directory -Force -Path dist/Tunnel-notices | Out-Null
    Get-ChildItem windows/official -File | Where-Object Extension -ne '.exe' | Copy-Item -Destination dist/Tunnel-notices
    Get-FileHash $exe
} finally {
    $env:PYTHONPATH = $oldPath
    Pop-Location
}
