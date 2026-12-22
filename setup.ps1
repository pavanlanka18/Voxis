$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $python = '.\.venv\Scripts\python.exe'
    if (-not (Test-Path $python)) {
        if (Get-Command py -ErrorAction SilentlyContinue) {
            py -3 -m venv .venv
        } elseif (Get-Command python -ErrorAction SilentlyContinue) {
            python -m venv .venv
        } else {
            throw 'Install Python 3.12 or 3.13 with the Python launcher or add python to PATH.'
        }
        if ($LASTEXITCODE) { throw 'Virtual environment creation failed.' }
    }
    & $python -m pip install -r requirements.txt
    if ($LASTEXITCODE) { throw 'Dependency installation failed.' }
    & $python -m pytest -q
    if ($LASTEXITCODE) { throw 'Tests failed.' }
} finally {
    Pop-Location
}
