[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$GameDir,
    [string]$ShortcutPath
)
$ErrorActionPreference = 'Stop'
$game = (Resolve-Path -LiteralPath $GameDir).Path
$exe = Join-Path $game 'Bloodline.exe'
if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'The game folder must contain Bloodline.exe.' }
if (!$ShortcutPath) {
    $root = Split-Path $PSScriptRoot -Parent
    $folder = Join-Path $root 'local-build'
    New-Item -ItemType Directory -Force -Path $folder | Out-Null
    $ShortcutPath = Join-Path $folder ((Split-Path $game -Leaf) + '.lnk')
}
$link = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ShortcutPath)
if ([IO.Path]::GetExtension($link) -ne '.lnk') { throw 'The shortcut path must end in .lnk.' }
if (Test-Path -LiteralPath $link) { throw 'The shortcut already exists. Choose a new path.' }
if (!(Test-Path -LiteralPath (Split-Path $link -Parent) -PathType Container)) { throw 'The shortcut folder does not exist.' }

$shellObject = New-Object -ComObject WScript.Shell
$shortcut = $shellObject.CreateShortcut($link)
$shortcut.TargetPath = $exe
$shortcut.WorkingDirectory = $game
$shortcut.Description = 'Bloodline test launch'
$shortcut.Save()
$check = $shellObject.CreateShortcut($link)
if ($check.TargetPath -ne $exe -or $check.WorkingDirectory -ne $game) {
    throw 'The saved shortcut did not retain the expected target and working directory.'
}
Write-Host "Created $link"
