[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$source = Join-Path $root 'local-portable-src'
$detours = Join-Path $root 'local-detours-src'
$out = Join-Path $root 'local-build/portable-release'
if ((Test-Path $source) -or (Test-Path $detours) -or (Test-Path $out)) {
    throw 'Build directories already exist. Preserve or remove the local build directories before rebuilding.'
}
function Invoke-CheckedCommand {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE." }
}
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw 'Visual Studio with the x86 C++ tools and Windows SDK is required.' }
Invoke-CheckedCommand git @('clone', '--no-checkout', 'https://github.com/SuiMachine/Bloodline-Sui-Fix.git', $source)
Invoke-CheckedCommand git @('-C', $source, 'sparse-checkout', 'set', '--no-cone', '/dinput8/*', '/Release/dinput8.ini', '/LICENSE.md', '/.gitmodules', '/externals/inireader')
Invoke-CheckedCommand git @('-C', $source, 'checkout', 'cff765d67da3bcd66254a170c711d49001eb1fd7')
Invoke-CheckedCommand git @('-C', $source, 'config', 'submodule.externals/inireader.url', 'https://github.com/ThirteenAG/IniReader.git')
Invoke-CheckedCommand git @('-C', $source, 'submodule', 'update', '--init', '--recursive')
Invoke-CheckedCommand py @('-3', (Join-Path $PSScriptRoot 'Stage-SuiSources.py'), $source)
Invoke-CheckedCommand git @('-C', $source, 'apply', (Join-Path $PSScriptRoot 'portable-sui.patch'))
Invoke-CheckedCommand git @('clone', 'https://github.com/microsoft/Detours.git', $detours)
Invoke-CheckedCommand git @('-C', $detours, 'checkout', 'e4bfd6b03e50de46b47abfbd1e46b384f0c5f833')
Invoke-CheckedCommand py @('-3', (Join-Path $PSScriptRoot 'Prepare-PortableSui.py'), $source)
$vcvars = Join-Path $vs 'VC/Auxiliary/Build/vcvarsall.bat'
$buildCmd = Join-Path $root 'local-build/portable-detours.cmd'
New-Item -ItemType Directory -Force -Path (Split-Path $buildCmd -Parent) | Out-Null
@("@echo off", "call `"$vcvars`" x86", "if errorlevel 1 exit /b 1",
  "cd /d `"$detours\src`"", "nmake", "exit /b %errorlevel%") |
    Set-Content -LiteralPath $buildCmd -Encoding ascii
Invoke-CheckedCommand cmd.exe @('/d', '/c', $buildCmd)
New-Item -ItemType Directory -Path $out | Out-Null
$msbuild = Join-Path $vs 'MSBuild/Current/Bin/MSBuild.exe'
Invoke-CheckedCommand $msbuild @((Join-Path $source 'dinput8/dinput8.vcxproj'),
    '/nologo', '/m', '/p:Configuration=Release', '/p:Platform=Win32',
    '/p:WindowsTargetPlatformVersion=10.0.19041.0', "/p:OutDir=$out\")
Invoke-CheckedCommand py @('-3', (Join-Path $PSScriptRoot 'Finish-PortableSui.py'), $source, $out)
Write-Host "Portable experimental proxy built in $out"
