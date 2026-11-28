# Käynnistää Työnhaku-webappin taustalla aina kun kirjaudut Windowsiin, ja avaa toimintaloki-ikkunan
# (monitor.ps1), josta näkee mitä jobhunter tekee. Ikkunan sulkeminen ei pysäytä jobhunteria.
# Aja PowerShellissä tässä kansiossa:  powershell -ExecutionPolicy Bypass -File .\install_autostart.ps1
# Ilman loki-ikkunaa:                  powershell -ExecutionPolicy Bypass -File .\install_autostart.ps1 -NoMonitor
# Etäkäyttöä varten (kone käynnistyy uudelleen kun olet poissa, esim. Windows Update tai sähkökatko):
#   järjestelmänvalvojan PowerShellissä  .\install_autostart.ps1 -AtStartup
#   Jobhunter käynnistyy heti koneen käynnistyessä, ilman kirjautumista (salasanaa ei tallenneta: S4U).
param([switch]$NoMonitor, [switch]$AtStartup)
# Selaimessa: http://127.0.0.1:8765   Loki: data\jobhunter.log   Poisto: remove_autostart.ps1
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $py) {
    $p = (Get-Command python.exe -ErrorAction SilentlyContinue).Source
    if ($p) { $py = Join-Path (Split-Path $p) "pythonw.exe" }
}
if (-not $py -or -not (Test-Path $py)) {
    Write-Host "pythonw.exe ei löytynyt. Asenna Python ja varmista, että se on PATHissa."
    exit 1
}
$action = New-ScheduledTaskAction -Execute $py -Argument "webapp.py --no-browser" -WorkingDirectory $dir
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
# kaatuessaan jobhunter käynnistyy uudelleen minuutin päästä (enintään 5 kertaa)
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1)
if ($AtStartup) {
    $admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $admin) {
        Write-Host "-AtStartup vaatii järjestelmänvalvojan PowerShellin (Suorita järjestelmänvalvojana)."
        exit 1
    }
    $startup = New-ScheduledTaskTrigger -AtStartup
    $principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType S4U -RunLevel Limited
    Register-ScheduledTask -TaskName "Jobhunter" -Action $action -Trigger $startup -Principal $principal -Settings $settings `
        -Description "Työnhaku-webapp taustalla (käynnistyy koneen mukana)" -Force | Out-Null
} else {
    Register-ScheduledTask -TaskName "Jobhunter" -Action $action -Trigger $trigger -Settings $settings `
        -Description "Työnhaku-webapp taustalla" -Force | Out-Null
}
# käynnissä oleva vanha versio pysäytetään, jotta uusi koodi tulee käyttöön (muuten Start ei tee mitään)
Stop-ScheduledTask -TaskName "Jobhunter" -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process -Filter "Name = 'pythonw.exe' OR Name = 'python.exe'" |
    Where-Object { $_.CommandLine -match 'webapp\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Start-Sleep -Seconds 2
Start-ScheduledTask -TaskName "Jobhunter"

if ($NoMonitor) {
    Unregister-ScheduledTask -TaskName "Jobhunter monitor" -Confirm:$false -ErrorAction SilentlyContinue
} else {
    $mon = New-ScheduledTaskAction -Execute "powershell.exe" -WorkingDirectory $dir `
        -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$dir\monitor.ps1`""
    Register-ScheduledTask -TaskName "Jobhunter monitor" -Action $mon -Trigger $trigger -Settings $settings `
        -Description "Jobhunterin toimintaloki-ikkuna" -Force | Out-Null
    Start-ScheduledTask -TaskName "Jobhunter monitor"
}
if ($AtStartup) {
    Write-Host "Valmis. Jobhunter käynnistyy jatkossa koneen mukana, myös ilman kirjautumista."
    Write-Host "Etäkäyttö: Tailscale-sovelluksessa Preferences -> Run unattended päälle, ja tailscale serve --bg 8765."
} else {
    Write-Host "Valmis. Työnhaku käynnistyy jatkossa kirjautuessasi ja on osoitteessa http://127.0.0.1:8765"
}
