# build.ps1 - build a portable HarExtractor.exe with one command.
#
# Prerequisites: Python 3.8+ on PATH and the runtime/build dependencies:
#     pip install -r requirements.txt
#
# Run from PowerShell in the project root:
#     .\build.ps1
#
# Output: dist\HarExtractor.exe (single file, no installer, no Python needed).

# Move to the folder that contains this script.
Set-Location -Path $PSScriptRoot

# Resolve the Python launcher (prefer the "py" launcher, fall back to "python").
$python = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "python" }

# Make sure PyInstaller is available.
if (-not (Get-Command pyinstaller -ErrorAction SilentlyContinue)) {
    Write-Host "PyInstaller not found. Installing..."
    & $python -m pip install pyinstaller
}

# Compile translation catalogs (.po -> .mo) so language switching works
# inside the packaged application. Requires no external gettext toolchain.
Write-Host "Compiling translation catalogs..."
& $python tools/compile_mo.py
if ($LASTEXITCODE -ne 0) {
    Write-Host "Failed to compile translations. Aborting."
    exit 1
}

# Remove previous build artifacts.
Remove-Item -Recurse -Force dist, build -ErrorAction SilentlyContinue
Remove-Item HarExtractor.spec -ErrorAction SilentlyContinue

# Bundle the application. Data folders are embedded and resolved at runtime
# through resource_path() (which honors PyInstaller's sys._MEIPASS).
pyinstaller main.py `
  --onefile `
  --noconsole `
  --name HarExtractor `
  --icon=icon/ihar.ico `
  --distpath dist `
  --workpath build `
  --specpath . `
  --add-data "assets;assets" `
  --add-data "locale;locale" `
  --add-data "config;config"

# Clean up the generated spec file.
Remove-Item HarExtractor.spec -ErrorAction SilentlyContinue

if (Test-Path "dist/HarExtractor.exe") {
    Write-Host ""
    Write-Host "Build finished. File: dist/HarExtractor.exe"
} else {
    Write-Host ""
    Write-Host "Build failed: dist/HarExtractor.exe was not produced."
    exit 1
}
