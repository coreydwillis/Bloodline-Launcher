[CmdletBinding()]
param(
    [string]$FrameworkPath = (Join-Path (Split-Path $PSScriptRoot -Parent) 'local-psylaunch'),
    [string]$OutputPath
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$framework = (Resolve-Path -LiteralPath $FrameworkPath).Path
$revision = (& git -C $framework rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $revision -ne '0655dec983cf2628c821ab587a3c37e7d24b4c30') {
    throw 'Use the pinned Psylaunch revision listed in docs/launcher.md.'
}
if (!$OutputPath) { $OutputPath = Join-Path $root 'local-build/branded-shell/BloodlineLauncher.exe' }
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputPath)
$parent = Split-Path $output -Parent
$stage = Join-Path $parent ('source-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $stage | Out-Null
& py -3 (Join-Path $PSScriptRoot 'Prepare-BrandedShell.py') $framework $stage (Join-Path $root 'launcher/launcher.json')
if ($LASTEXITCODE -ne 0) { throw 'Could not stage branded shell sources.' }
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$vs = & $vswhere -latest -products * -property installationPath
$csc = Join-Path $vs 'MSBuild/Current/Bin/Roslyn/csc.exe'
if (!(Test-Path -LiteralPath $csc)) { throw 'Roslyn csc.exe not found.' }
$windows = Join-Path $framework 'platforms/windows'
$fw = Join-Path $env:WINDIR 'Microsoft.NET/Framework/v4.0.30319'
$refs = @('System.dll', 'System.Core.dll', 'System.Drawing.dll', 'System.Windows.Forms.dll') | ForEach-Object { "/reference:$fw\$_" }
$sources = @(
    Get-ChildItem (Join-Path $windows 'Core/*.cs') | Where-Object { $_.Name -notin @('SelfUpdater.cs', 'Drivers.cs') } | ForEach-Object FullName
    Get-ChildItem (Join-Path $windows 'Shell/*.cs') | Where-Object { $_.Name -notin @('HomePanel.cs', 'LauncherForm.cs', 'LifecycleDialogs.cs', 'Program.cs') } | ForEach-Object FullName
    Get-ChildItem (Join-Path $stage '*.cs') | ForEach-Object FullName
    Get-ChildItem (Join-Path $PSScriptRoot 'windows/Bloodline*.cs') | ForEach-Object FullName
)
$manifest = Join-Path $windows 'app.manifest'
& $csc /nologo /target:winexe /optimize+ /langversion:7.3 /warnaserror+ /platform:anycpu "/win32manifest:$manifest" "/out:$output" @refs @sources
if ($LASTEXITCODE -ne 0) { throw 'Branded shell compilation failed.' }
Write-Host "Built $output"
