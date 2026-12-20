$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
$outputDirectory = Split-Path -Parent $projectRoot
$buildDirectory = Join-Path $projectRoot "build"

if (-not (Test-Path $python)) {
    throw "Create the project virtual environment first. See START_HERE.txt."
}

Push-Location $projectRoot
try {
    & $python -m pip install -r requirements-build.txt
    if ($LASTEXITCODE -ne 0) {
        throw "Could not install the executable build requirements."
    }

    & $python -m PyInstaller `
        --noconfirm `
        --clean `
        --onefile `
        --console `
        --name Aerova_Airline_Reservation_System `
        --distpath $outputDirectory `
        --workpath (Join-Path $buildDirectory "pyinstaller") `
        --specpath $buildDirectory `
        --add-data "$projectRoot\templates;templates" `
        --add-data "$projectRoot\static;static" `
        desktop_launcher.py
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed to create the executable."
    }
}
finally {
    Pop-Location
}
