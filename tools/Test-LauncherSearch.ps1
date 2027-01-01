[CmdletBinding()]
param(
    [string]$FrameworkPath = (Join-Path (Split-Path $PSScriptRoot -Parent) 'local-psylaunch')
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$framework = (Resolve-Path -LiteralPath $FrameworkPath).Path
$shell = Join-Path $framework 'platforms/windows/out/Psylaunch.exe'
if (!(Test-Path -LiteralPath $shell)) { throw 'Build Psylaunch first.' }
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$vs = & $vswhere -latest -products * -property installationPath
$csc = Join-Path $vs 'MSBuild/Current/Bin/Roslyn/csc.exe'
if (!(Test-Path -LiteralPath $csc)) { throw 'Roslyn csc.exe not found.' }
$work = Join-Path $root ('local-build/search-test-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $work | Out-Null
Copy-Item -LiteralPath $shell -Destination $work
$test = Join-Path $work 'SearchTest.exe'
& $csc /nologo /target:exe /r:System.Core.dll "/r:$shell" "/out:$test" (Join-Path $PSScriptRoot 'launcher-search-test.cs')
if ($LASTEXITCODE -ne 0) { throw 'Search test compilation failed.' }
& $test (Join-Path $root 'launcher') (Join-Path $framework 'core/std_controls.json')
if ($LASTEXITCODE -ne 0) { throw 'Search test failed.' }
