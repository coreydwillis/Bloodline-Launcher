[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$source = Join-Path $root 'local-psynet-ui'
$revision = '9bb1ed15ecde12fac2840e69a6fb743565c5311a'
if (!(Test-Path $source)) {
    & git clone https://github.com/coreydwillis/psynet-ui.git $source
    if ($LASTEXITCODE) { throw 'PsyNet UI clone failed.' }
    & git -C $source checkout $revision
    if ($LASTEXITCODE) { throw 'PsyNet UI checkout failed.' }
}
$head = & git -C $source rev-parse HEAD
if ($LASTEXITCODE -or $head -ne $revision) { throw 'PsyNet UI revision does not match the tested revision.' }
$changes = & git -C $source status --porcelain --untracked-files=no
if ($LASTEXITCODE -or $changes) { throw 'PsyNet UI has tracked changes. Use a clean checkout for the preview.' }
$cmake = (Get-Command cmake -ErrorAction SilentlyContinue).Source
if (!$cmake) {
    $vs = & "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -property installationPath
    $cmake = Join-Path $vs 'Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe'
}
$build = Join-Path $root 'local-build/psynet-preview'
& $cmake -S (Join-Path $PSScriptRoot 'psynet-preview') -B $build -A Win32 "-DPSYNET_UI_SOURCE=$source"
if ($LASTEXITCODE) { throw 'Preview configuration failed.' }
& $cmake --build $build --config Release --target bloodline_ui_preview bloodline_menu_test bloodline_overlay_gl_test bloodline_overlay_plugin
if ($LASTEXITCODE) { throw 'Preview build failed.' }
& $cmake --build $build --config Release --target RUN_TESTS
if ($LASTEXITCODE) { throw 'Preview test failed.' }
