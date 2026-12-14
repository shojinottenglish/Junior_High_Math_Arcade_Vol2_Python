$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$url = 'https://www.python.org/ftp/python/3.12.9/python-3.12.9-embed-amd64.zip'
$zip = Join-Path $root 'python_embed_tmp.zip'
$dir = Join-Path $root 'python_runtime'

Write-Host 'Downloading official Python 3.12 Portable (about 11MB)...'
Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
if (Test-Path $dir) { Remove-Item -Recurse -Force $dir }
Expand-Archive -Path $zip -DestinationPath $dir -Force
Remove-Item -Force $zip

$pth = Get-ChildItem -Path $dir -Filter '*._pth' | Select-Object -First 1
if ($pth) {
    $c = Get-Content $pth.FullName -Raw
    $c = $c -replace '#import site', 'import site'
    if ($c -notmatch '(?m)^\.\.$') {
        $c = $c.TrimEnd() + [Environment]::NewLine + '..' + [Environment]::NewLine + '.' + [Environment]::NewLine
    }
    Set-Content -Path $pth.FullName -Value $c -Encoding ASCII
}
Write-Host '[OK] Portable Python 3.12 is ready in python_runtime!'
