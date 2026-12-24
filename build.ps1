$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
python -m ziglang cc -shared -O3 desktop/arm.c -o desktop/arm.dll
if ($LASTEXITCODE) { throw 'C compilation failed' }
python -m PyInstaller --noconfirm --onefile --windowed --name Tentacles --icon desktop/icon.ico --add-binary "desktop/arm.dll;." --add-data "desktop/icon.png;." --exclude-module numpy --exclude-module PIL desktop/main.py
if ($LASTEXITCODE) { throw 'PyInstaller failed' }
