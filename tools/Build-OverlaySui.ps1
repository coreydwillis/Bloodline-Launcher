[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$base = Join-Path $root 'local-portable-src'
$source = Join-Path $root 'local-overlay-src'
$detours = Join-Path $root 'local-detours-src'
$out = Join-Path $root 'local-build/overlay-experiment'
$plugin = Join-Path $root 'local-build/psynet-preview/Release/BloodlineOverlay.dll'
if ((Test-Path $source) -or (Test-Path $out)) { throw 'Experimental build directories already exist. Preserve them or choose a fresh workspace.' }
if (!(Test-Path (Join-Path $base '.git')) -or !(Test-Path (Join-Path $detours 'lib.X86/detours.lib'))) {
    throw 'Build the pinned portable Sui prerequisites first with Build-PortableSui.ps1.'
}
function Invoke-CheckedOverlayCommand {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE." }
}
& (Join-Path $PSScriptRoot 'Build-PsyUIPreview.ps1')
if ($LASTEXITCODE -ne 0 -or !(Test-Path $plugin)) { throw 'PsyNet UI build failed.' }
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw 'Visual Studio x86 C++ tools are required.' }
Invoke-CheckedOverlayCommand git @('clone', '--no-hardlinks', '--no-checkout', $base, $source)
Invoke-CheckedOverlayCommand git @('-C', $source, 'sparse-checkout', 'set', '--no-cone', '/dinput8/*', '/Release/dinput8.ini', '/LICENSE.md', '/.gitmodules', '/externals/inireader')
Invoke-CheckedOverlayCommand git @('-C', $source, 'checkout', 'cff765d67da3bcd66254a170c711d49001eb1fd7')
Invoke-CheckedOverlayCommand git @('-C', $source, 'config', 'submodule.externals/inireader.url', (Join-Path $base 'externals/inireader'))
Invoke-CheckedOverlayCommand git @('-c', 'protocol.file.allow=always', '-C', $source, 'submodule', 'update', '--init', '--recursive')
Invoke-CheckedOverlayCommand py @('-3', (Join-Path $PSScriptRoot 'Stage-SuiSources.py'), $source)
Invoke-CheckedOverlayCommand git @('-C', $source, 'apply', (Join-Path $PSScriptRoot 'portable-sui.patch'))
Invoke-CheckedOverlayCommand py @('-3', (Join-Path $PSScriptRoot 'Prepare-PortableSui.py'), $source)
Invoke-CheckedOverlayCommand py @('-3', (Join-Path $PSScriptRoot 'Prepare-OverlaySui.py'), $source)
New-Item -ItemType Directory -Path $out | Out-Null
$msbuild = Join-Path $vs 'MSBuild/Current/Bin/MSBuild.exe'
Invoke-CheckedOverlayCommand $msbuild @((Join-Path $source 'dinput8/dinput8.vcxproj'),
    '/nologo', '/m', '/p:Configuration=Release', '/p:Platform=Win32',
    '/p:WindowsTargetPlatformVersion=10.0.19041.0', "/p:OutDir=$out\")
Invoke-CheckedOverlayCommand py @('-3', (Join-Path $PSScriptRoot 'Finish-OverlaySui.py'), $source, $out, $plugin)
Write-Host "Experimental overlay build: $out"
