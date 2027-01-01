[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$MsiPath,
    [Parameter(Mandatory = $true)][string]$SubtitlesPath,
    [switch]$ListUnmatched,
    [string]$ExportTablesPath
)
$ErrorActionPreference = 'Stop'
$installer = New-Object -ComObject WindowsInstaller.Installer
$database = $installer.OpenDatabase((Resolve-Path -LiteralPath $MsiPath).Path, 0)
$quote = [char]96
function Read-MsiTable([string]$Table, [string[]]$Columns) {
    $fields = ($Columns | ForEach-Object { "$quote$_$quote" }) -join ','
    $view = $database.OpenView("SELECT $fields FROM $quote$Table$quote")
    $null = $view.Execute()
    try {
        while ($record = $view.Fetch()) {
            $row = @{}
            for ($index = 0; $index -lt $Columns.Count; $index++) {
                $row[$Columns[$index]] = $record.StringData($index + 1)
            }
            $row
        }
    } finally { $null = $view.Close() }
}
function Get-LongTargetName([string]$Name) {
    return (($Name -split ':')[0] -split '\|')[-1]
}
$directories = @{}
foreach ($row in Read-MsiTable 'Directory' @('Directory', 'Directory_Parent', 'DefaultDir')) {
    if ($row -isnot [hashtable] -or !$row['Directory']) { throw 'Invalid MSI directory row.' }
    $directories[$row.Directory] = $row
}
$components = @{}
foreach ($row in Read-MsiTable 'Component' @('Component', 'Directory_')) {
    $components[$row.Component] = $row.Directory_
}
$cache = @{ INSTALLDIR = '' }
function Get-InstallRelative([string]$Directory, [string[]]$Visited = @()) {
    if ($cache.ContainsKey($Directory)) { return $cache[$Directory] }
    if (!$Directory -or !$directories.ContainsKey($Directory) -or $Directory -in $Visited) { return $null }
    $row = $directories[$Directory]
    $parent = Get-InstallRelative $row.Directory_Parent ($Visited + $Directory)
    if ($null -eq $parent) { return $null }
    $name = Get-LongTargetName $row.DefaultDir
    $relative = if (!$name -or $name -eq '.') { $parent } elseif (!$parent) { $name } else { "$parent/$name" }
    $cache[$Directory] = $relative
    return $relative
}
$installed = @{}
foreach ($row in Read-MsiTable 'File' @('FileName', 'Component_')) {
    $directory = Get-InstallRelative $components[$row.Component_]
    if ($null -eq $directory) { continue }
    $name = Get-LongTargetName $row.FileName
    $relative = if ($directory) { "$directory/$name" } else { $name }
    $installed[$relative] = $true
}
$root = (Resolve-Path -LiteralPath $SubtitlesPath).Path
if ((Split-Path $root -Leaf) -ieq 'Czech') { $root = Split-Path $root -Parent }
$files = Get-ChildItem -LiteralPath $root -File -Recurse
$results = foreach ($file in $files) {
    $relative = $file.FullName.Substring($root.Length + 1).Replace('\', '/')
    [pscustomobject]@{ Path = $relative; Extension = $file.Extension.ToLowerInvariant(); Match = $installed.ContainsKey($relative) }
}
$results | Group-Object Extension, Match | Select-Object Name, Count
if ($ListUnmatched) { $results | Where-Object { !$_.Match } | Select-Object Path }
if ($ExportTablesPath) {
    $tables = @{
        Directory = @(Read-MsiTable 'Directory' @('Directory', 'Directory_Parent', 'DefaultDir'))
        Component = @(Read-MsiTable 'Component' @('Component', 'Directory_'))
        File = @(Read-MsiTable 'File' @('File', 'FileName', 'Component_', 'FileSize'))
    }
    $json = $tables | ConvertTo-Json -Depth 5 -Compress
    $output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ExportTablesPath)
    $stream = [IO.File]::Open($output, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
    try {
        $bytes = [Text.Encoding]::UTF8.GetBytes($json)
        $stream.Write($bytes, 0, $bytes.Length)
    } finally { $stream.Dispose() }
}
