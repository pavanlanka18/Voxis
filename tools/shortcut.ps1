param([switch]$Remove)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = (Resolve-Path "$root\.venv\Scripts\pythonw.exe").Path
$path = Join-Path ([Environment]::GetFolderPath('Startup')) 'Voxis shortcut.lnk'
$link = (New-Object -ComObject WScript.Shell).CreateShortcut($path)
if ((Test-Path -LiteralPath $path) -and ($link.TargetPath -ne $python -or $link.Arguments -ne '-m app.launcher')) {
    throw 'A different startup shortcut already uses this name.'
}
if ($Remove) {
    if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path }
    Start-Process -FilePath $python -WorkingDirectory $root -WindowStyle Hidden -ArgumentList '-m app.launcher --quit' -Wait
    Write-Output 'Shortcut launcher removed. Restart the tray for standalone shortcuts.'
    return
}
$link.TargetPath = $python
$link.Arguments = '-m app.launcher'
$link.WorkingDirectory = $root
$link.Description = 'Listen for Ctrl+Space to start Voxis on demand'
$link.Save()
Start-Process -FilePath $python -WorkingDirectory $root -WindowStyle Hidden -ArgumentList $link.Arguments
Write-Output "Installed shortcut launcher at $path"
