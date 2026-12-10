param([Parameter(Mandatory=$true)][string]$Portal,[Parameter(Mandatory=$true)][string]$Icon)
$ErrorActionPreference = 'Stop'
$desktopPath = [Environment]::GetFolderPath('Desktop')
$windowsShell = New-Object -ComObject WScript.Shell
$shortcutPath = Join-Path $desktopPath 'Ketket Datapacks Development Center.lnk'
$launcherPath = Join-Path $Portal 'Development Center.cmd'
$link = $windowsShell.CreateShortcut($shortcutPath)
if ((Test-Path -LiteralPath $shortcutPath) -and $link.TargetPath -ne $launcherPath) {
    throw 'A shortcut with this name already points to a different location.'
}
$link.TargetPath = $launcherPath
$link.WorkingDirectory = $Portal
$link.IconLocation = $Icon
$link.Save()
