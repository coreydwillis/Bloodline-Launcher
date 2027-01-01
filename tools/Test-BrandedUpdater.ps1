[CmdletBinding()]
param([switch]$Live)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$shell = Join-Path $root 'local-build/branded-shell/BloodlineLauncher.exe'
if (!(Test-Path -LiteralPath $shell)) { throw 'Build the branded shell first.' }
$stage = Join-Path $root ('local-build/updater-test-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $stage | Out-Null
Copy-Item -LiteralPath $shell -Destination $stage
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$vs = & $vswhere -latest -products * -property installationPath
$csc = Join-Path $vs 'MSBuild/Current/Bin/Roslyn/csc.exe'
$test = Join-Path $stage 'TestUpdater.exe'
& $csc /nologo /target:exe /langversion:7.3 "/r:$shell" "/out:$test" (Join-Path $PSScriptRoot 'windows/BloodlineGitHubAuth.cs') (Join-Path $PSScriptRoot 'windows/Test-BrandedUpdater.cs')
if ($LASTEXITCODE -ne 0) { throw 'Updater test compilation failed.' }
& $test
if ($LASTEXITCODE -ne 0) { throw 'Updater checks failed.' }
if ($Live) {
    & $test --live
    if ($LASTEXITCODE -ne 0) { throw 'Live private release check failed.' }
}
