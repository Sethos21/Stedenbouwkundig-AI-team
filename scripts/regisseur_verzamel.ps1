[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Adres,
    [Parameter(Mandatory = $true)][string]$Peildatum,
    [Parameter(Mandatory = $true)][string]$BeschikbaarOp,
    [switch]$Live
)
$ErrorActionPreference = 'Stop'
if (-not $Live) { throw 'Live opt-in vereist: gebruik -Live.' }
if (-not $env:DSO_API_KEY) { throw 'DSO_API_KEY ontbreekt in deze PowerShell-omgeving.' }
$root = Split-Path -Parent $PSScriptRoot
$python = Get-Item -LiteralPath "$root/.tools/source-venv/Scripts/python.exe" -ErrorAction SilentlyContinue
if (-not $python) {
    $python = Get-ChildItem -LiteralPath "$root/.tools/python" -Filter python.exe -Recurse | Select-Object -First 1
}
if (-not $python) { throw 'Lokale Python ontbreekt; zie README.md.' }
# De sleutel gaat via de omgeving mee, nooit als argument of in uitvoer.
& $python.FullName -B "$PSScriptRoot/regisseur_verzamel.py" --live --adres $Adres --peildatum $Peildatum --beschikbaar-op $BeschikbaarOp
if ($LASTEXITCODE -ne 0) { throw 'Verzamelen gestopt; geschoonde status staat hierboven.' }
