@echo off
chcp 65001 >nul
cd /d "%~dp0..\.."
set "PASTA=%LOCALAPPDATA%\painel-investidor10"
if not exist "%PASTA%\log" mkdir "%PASTA%\log"
set "LOG=%PASTA%\log\agendado.log"
set "ORIGEM=%PASTA%\lancamentos.js"

echo ==== %date% %time% ==== >> "%LOG%"
git fetch -q origin main >> "%LOG%" 2>&1
git show origin/main:dados/lancamentos_assistente.js > "%ORIGEM%" 2>> "%LOG%"
if errorlevel 1 (
  echo [origem] reserva local >> "%LOG%"
  copy /Y "dados\lancamentos_assistente.js" "%ORIGEM%" >nul
) else (
  echo [origem] origin/main >> "%LOG%"
)

node "tools\investidor10\sincronizar.js" --confirmar --agendado --origem "%ORIGEM%" >> "%LOG%" 2>&1
exit /b %errorlevel%
