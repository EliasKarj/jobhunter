# Jobhunterin toimintaloki reaaliajassa: haut, indeksointi, CV-paneelit, PDF:t, projektiskanneri ja virheet.
# Ikkunan sulkeminen ei pysäytä jobhunteria (se pyörii taustalla). Avaa ikkuna uudelleen: monitor.bat
$Host.UI.RawUI.WindowTitle = "Jobhunter - toimintaloki"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path

# datakansio kuten datadir.py: ympäristömuuttuja, .env-rivi JOBHUNTER_DATA tai oletus <repo>\data
$data = $env:JOBHUNTER_DATA
$envFile = Join-Path $dir ".env"
if (-not $data -and (Test-Path $envFile)) {
    $line = Get-Content $envFile -Encoding UTF8 | Where-Object { $_ -match '^\s*JOBHUNTER_DATA\s*=' } | Select-Object -First 1
    if ($line) { $data = ($line -split '=', 2)[1].Trim().Trim('"').Trim("'") }
}
if (-not $data) { $data = Join-Path $dir "data" }
$log = Join-Path $data "activity.log"

Write-Host "Jobhunter - toimintaloki" -ForegroundColor Cyan
Write-Host "Selaimessa: http://127.0.0.1:8765   Loki: $log" -ForegroundColor DarkGray
Write-Host "Tämän ikkunan voi sulkea: jobhunter jatkaa taustalla." -ForegroundColor DarkGray
Write-Host ""
if (-not (Test-Path $log)) {
    Write-Host "Odotetaan, että jobhunter käynnistyy..." -ForegroundColor DarkGray
    $waited = 0
    while (-not (Test-Path $log)) {
        Start-Sleep -Seconds 5
        $waited += 5
        if ($waited -eq 60) {
            Write-Host "Ei vielä lokia. Jos jobhunter oli käynnissä jo ennen päivitystä, se ajaa vanhaa versiota:" -ForegroundColor Yellow
            Write-Host "aja install_autostart.ps1 uudelleen tai käynnistä kone uudelleen." -ForegroundColor Yellow
        }
    }
}
Get-Content $log -Tail 40 -Wait -Encoding UTF8 | ForEach-Object {
    $color = "Gray"
    if ($_ -match '\[ERROR\]') { $color = "Red" }
    elseif ($_ -match '\[WARN') { $color = "Yellow" }
    elseif ($_ -match '\[OK') { $color = "Green" }
    Write-Host $_ -ForegroundColor $color
}
