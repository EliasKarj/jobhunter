# Poistaa automaattisen käynnistyksen. Jo käynnissä oleva sovellus sammuu uloskirjautuessa tai Tehtävienhallinnasta (pythonw.exe).
Unregister-ScheduledTask -TaskName "Jobhunter" -Confirm:$false
Unregister-ScheduledTask -TaskName "Jobhunter monitor" -Confirm:$false -ErrorAction SilentlyContinue
Write-Host "Automaattinen käynnistys poistettu."
