[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Path,
    [switch]$Sha256
)
$ErrorActionPreference = 'Stop'
$file = Get-Item -LiteralPath $Path
$stream = [System.IO.File]::OpenRead($file.FullName)
try {
    $sectorSize = 0
    $dataOffset = 0
    foreach ($layout in @(@(2048, 0), @(2352, 16), @(2352, 24))) {
        $stream.Position = 16 * $layout[0] + $layout[1] + 1
        $signature = New-Object byte[] 5
        if ($stream.Read($signature, 0, 5) -eq 5 -and
            [Text.Encoding]::ASCII.GetString($signature) -eq 'CD001') {
            $sectorSize = $layout[0]
            $dataOffset = $layout[1]
            break
        }
    }
    if (!$sectorSize) { throw 'No supported ISO 9660 volume descriptor found.' }
    function Read-DiscBlock([long]$Block) {
        $stream.Position = $Block * $sectorSize + $dataOffset
        $buffer = New-Object byte[] 2048
        $read = 0
        while ($read -lt 2048) {
            $n = $stream.Read($buffer, $read, 2048 - $read)
            if (!$n) { throw 'Unexpected end of disc image.' }
            $read += $n
        }
        return ,$buffer
    }
    $pvd = Read-DiscBlock 16
    if ($pvd[0] -ne 1) { throw 'First descriptor is not a primary volume descriptor.' }
    $volume = [Text.Encoding]::ASCII.GetString($pvd, 40, 32).Trim()
    $rootBlock = [BitConverter]::ToUInt32($pvd, 158)
    $rootLength = [BitConverter]::ToUInt32($pvd, 166)
    $queue = New-Object 'System.Collections.Generic.Queue[object]'
    $queue.Enqueue(@{ Block = $rootBlock; Length = $rootLength; Name = '' })
    $seen = New-Object 'System.Collections.Generic.HashSet[long]'
    $entries = New-Object 'System.Collections.Generic.List[object]'
    while ($queue.Count -gt 0) {
        $dir = $queue.Dequeue()
        if (!$seen.Add([long]$dir.Block)) { continue }
        for ($offset = 0; $offset -lt $dir.Length; $offset += 2048) {
            $block = Read-DiscBlock ($dir.Block + [math]::Floor($offset / 2048))
            $pos = 0
            while ($pos -lt 2048 -and $block[$pos] -gt 0) {
                $recordLength = [int]$block[$pos]
                if ($recordLength -lt 34 -or $pos + $recordLength -gt 2048) { throw 'Invalid directory record.' }
                $nameLength = [int]$block[$pos + 32]
                if ($nameLength -gt $recordLength - 33) { throw 'Invalid file identifier.' }
                if (!($nameLength -eq 1 -and $block[$pos + 33] -in @(0, 1))) {
                    $name = [Text.Encoding]::ASCII.GetString($block, $pos + 33, $nameLength) -replace ';[0-9]+$', ''
                    $relative = if ($dir.Name) { "$($dir.Name)/$name" } else { $name }
                    $extent = [BitConverter]::ToUInt32($block, $pos + 2)
                    $length = [BitConverter]::ToUInt32($block, $pos + 10)
                    $isDir = ($block[$pos + 25] -band 2) -ne 0
                    $entries.Add(@{ path = $relative; bytes = $length; directory = $isDir })
                    if ($isDir) { $queue.Enqueue(@{ Block = $extent; Length = $length; Name = $relative }) }
                }
                $pos += $recordLength
            }
        }
    }
} finally {
    $stream.Dispose()
}
$hash = if ($Sha256) { (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash } else { $null }
[pscustomobject]@{
    image = $file.Name
    bytes = $file.Length
    sectorSize = $sectorSize
    volume = $volume
    sha256 = $hash
    entries = $entries
}
