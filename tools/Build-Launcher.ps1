[CmdletBinding()]
param(
    [string]$FrameworkPath = (Join-Path (Split-Path $PSScriptRoot -Parent) 'local-psylaunch'),
    [string]$GameDir,
    [string]$DataDir,
    [switch]$Run
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$framework = (Resolve-Path -LiteralPath $FrameworkPath).Path
$manifest = (Resolve-Path -LiteralPath (Join-Path $root 'launcher')).Path
$schemas = Join-Path $framework 'schemas'
$catalog = Join-Path $framework 'core/std_controls.json'
$lint = Join-Path $framework 'tools/lint_manifest.py'
& py -3 $lint $manifest --schemas-dir $schemas --std-catalog $catalog
if ($LASTEXITCODE -ne 0) { throw 'Psylaunch manifest validation failed.' }
& (Join-Path $framework 'platforms/windows/build.ps1')
if ($LASTEXITCODE -ne 0) { throw 'Psylaunch build failed.' }
$exe = Join-Path $root 'local-build/branded-shell/BloodlineLauncher.exe'
& (Join-Path $PSScriptRoot 'Build-BrandedShell.ps1') -FrameworkPath $framework -OutputPath $exe
if ($LASTEXITCODE -ne 0) { throw 'Branded shell build failed.' }
$local = Join-Path $root 'local-build'
New-Item -ItemType Directory -Force -Path $local | Out-Null
$data = if ($DataDir) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($DataDir) } else { Join-Path $local 'data' }
$tree = Join-Path $local 'ui-tree.json'
$arguments = @('--manifest', ('"' + $manifest + '"'), '--std-catalog', ('"' + $catalog + '"'),
               '--data-dir', ('"' + $data + '"'))
$check = Start-Process -FilePath $exe -ArgumentList ($arguments + @('--dump-ui-tree', ('"' + $tree + '"'))) -WindowStyle Hidden -Wait -PassThru
if ($check.ExitCode -ne 0 -or !(Test-Path -LiteralPath $tree)) { throw 'Psylaunch UI tree check failed.' }
Write-Host "Validated UI tree at $tree"
if ($Run) {
    if ($GameDir) {
        $selected = (Resolve-Path -LiteralPath $GameDir).Path
        $arguments += @('--game-dir', ('"' + $selected + '"'))
    }
    Start-Process -FilePath $exe -ArgumentList $arguments
}
