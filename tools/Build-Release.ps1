[CmdletBinding()]
param(
    [string]$FrameworkPath = (Join-Path (Split-Path $PSScriptRoot -Parent) 'local-psylaunch'),
    [string]$OutputDir,
    [string]$PortableSuiDir,
    [switch]$SkipInstaller
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$framework = (Resolve-Path -LiteralPath $FrameworkPath).Path
$revision = (& git -C $framework rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $revision -ne '0655dec983cf2628c821ab587a3c37e7d24b4c30') {
    throw 'Use the tested Psylaunch revision listed in docs/launcher.md.'
}
$local = Join-Path $root 'local-build'
New-Item -ItemType Directory -Force -Path $local | Out-Null
if (!$PortableSuiDir) {
    $PortableSuiDir = Join-Path $local 'portable-release'
    if (!(Test-Path -LiteralPath (Join-Path $PortableSuiDir 'portable-build.json'))) {
        & (Join-Path $PSScriptRoot 'Build-PortableSui.ps1')
        if ($LASTEXITCODE -ne 0) { throw 'Integrated compatibility build failed.' }
    }
}
$id = [Guid]::NewGuid().ToString('N')
$work = Join-Path $local ("package-work-" + $id)
New-Item -ItemType Directory -Path $work | Out-Null
if (!$OutputDir) { $OutputDir = Join-Path $local ("Bloodline-release-" + $id) }
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDir)
if (Test-Path -LiteralPath $output) { throw 'Release output must be a new directory.' }
if (!$SkipInstaller -and (Test-Path -LiteralPath ($output + '-updater'))) { throw 'Updater output must be a new directory.' }

$venv = Join-Path $local 'packaging-venv'
$python = Join-Path $venv 'Scripts/python.exe'
if (!(Test-Path -LiteralPath $python)) {
    & py -3 -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create packaging environment.' }
}
& $python -m pip install --disable-pip-version-check -r (Join-Path $PSScriptRoot 'packaging-requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Could not install pinned packaging dependencies.' }
& $python (Join-Path $framework 'tools/lint_manifest.py') (Join-Path $root 'launcher') --schemas-dir (Join-Path $framework 'schemas') --std-catalog (Join-Path $framework 'core/std_controls.json')
if ($LASTEXITCODE -ne 0) { throw 'Manifest validation failed.' }
& (Join-Path $framework 'platforms/windows/build.ps1')
if ($LASTEXITCODE -ne 0) { throw 'Psylaunch build failed.' }
& (Join-Path $PSScriptRoot 'Test-LauncherSearch.ps1') -FrameworkPath $framework
if ($LASTEXITCODE -ne 0) { throw 'Launcher search verification failed.' }
$shell = Join-Path $local 'branded-shell/BloodlineLauncher.exe'
& (Join-Path $PSScriptRoot 'Build-BrandedShell.ps1') -FrameworkPath $framework -OutputPath $shell
if ($LASTEXITCODE -ne 0) { throw 'Branded shell build failed.' }

& $python -m PyInstaller --noconfirm --onedir --name BloodlineAdapter --paths (Join-Path $root 'launcher') --distpath (Join-Path $work 'dist') --workpath (Join-Path $work 'build') --specpath $work (Join-Path $root 'launcher/adapter.py')
if ($LASTEXITCODE -ne 0) { throw 'Adapter build failed.' }
$prepareArgs = @((Join-Path $PSScriptRoot 'Prepare-Release.py'), '--root', $root, '--framework', $framework, '--shell', $shell, '--adapter', (Join-Path $work 'dist/BloodlineAdapter'), '--output', $output)
if ($PortableSuiDir) { $prepareArgs += @('--portable-sui', (Resolve-Path -LiteralPath $PortableSuiDir).Path) }
& $python @prepareArgs
if ($LASTEXITCODE -ne 0) { throw 'Release assembly failed.' }
& $python (Join-Path $PSScriptRoot 'Verify-Release.py') $output
if ($LASTEXITCODE -ne 0) { throw 'Frozen adapter verification failed.' }

$tree = Join-Path $work 'ui-tree.json'
$data = Join-Path $work 'test-data'
$argsForCheck = @('--data-dir', ('"' + $data + '"'), '--dump-ui-tree', ('"' + $tree + '"'))
$check = Start-Process -FilePath (Join-Path $output 'BloodlineLauncher.exe') -WorkingDirectory $output -ArgumentList $argsForCheck -WindowStyle Hidden -Wait -PassThru
if ($check.ExitCode -ne 0 -or !(Test-Path -LiteralPath $tree)) { throw 'Packaged UI tree check failed.' }
Write-Host "Verified release folder: $output"
if (!$SkipInstaller) {
    & (Join-Path $PSScriptRoot 'Build-UpdaterInstaller.ps1') -ReleaseDir $output -OutputDir ($output + '-updater')
    if ($LASTEXITCODE -ne 0) { throw 'Updater installer build failed.' }
}
