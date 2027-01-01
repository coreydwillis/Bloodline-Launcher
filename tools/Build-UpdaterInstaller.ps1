[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$ReleaseDir,
    [Parameter(Mandatory=$true)][string]$OutputDir,
    [string]$Compiler
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$release = (Resolve-Path -LiteralPath $ReleaseDir).Path
$inventory = Get-Content -LiteralPath (Join-Path $release 'release-manifest.json') -Raw | ConvertFrom-Json
$version = $inventory.productVersion
if ($version -notmatch '^\d+\.\d+\.\d+(?:-(?:alpha|beta|rc)\.\d+)?$') { throw 'Invalid release version.' }
$arch = switch -Regex ($inventory.architecture) {
    '^(AMD64|x86_64)$' { 'x64'; break }
    '^(ARM64|aarch64)$' { 'arm64'; break }
    default { throw 'Unsupported release architecture.' }
}
if (!(Test-Path -LiteralPath (Join-Path $release 'BloodlineLauncher.exe'))) { throw 'Branded launcher is missing.' }
if (!$Compiler) {
    $candidates = @((Join-Path $env:LOCALAPPDATA 'Programs/Inno Setup 6/ISCC.exe'),
        (Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6/ISCC.exe'))
    $Compiler = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}
if (!$Compiler -or !(Test-Path -LiteralPath $Compiler)) { throw 'Install Inno Setup 6 or pass -Compiler pointing to ISCC.exe.' }
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDir)
if (Test-Path -LiteralPath $output) { throw 'Installer output must be a new directory.' }
New-Item -ItemType Directory -Path $output | Out-Null
$stage = Join-Path $root ('local-build/installer-source-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $stage | Out-Null
$asset = "bloodline-$version-windows-$arch"
$include = Join-Path $PSScriptRoot 'windows/BloodlineInstaller.iss'
$wrapper = Join-Path $stage 'build.iss'
$lines = @("#define SourceDir `"$release`"", "#define OutputDir `"$output`"",
    "#define AppVersion `"$version`"", "#define AssetName `"$asset`"", "#include `"$include`"")
[System.IO.File]::WriteAllLines($wrapper, $lines, [System.Text.UTF8Encoding]::new($true))
& $Compiler $wrapper
if ($LASTEXITCODE -ne 0) { throw 'Installer compilation failed.' }
$installer = Join-Path $output ($asset + '.exe')
$hash = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLowerInvariant()
[System.IO.File]::WriteAllText((Join-Path $output 'SHA256SUMS'), "$hash  $asset.exe`n", [System.Text.Encoding]::ASCII)
Write-Host "Built $installer and SHA256SUMS"
