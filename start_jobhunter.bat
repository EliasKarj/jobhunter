@echo off
cd /d "%~dp0"
if not exist "frontend\dist\index.html" (
  where npm >nul 2>nul && (
    echo Kaannetaan kayttoliittyma ensimmaisella kerralla...
    pushd frontend && call npm install && call npm run build & popd
  )
)
python webapp.py
pause
