@echo off
rem Vigia semanal das carteiras publicas (agendada no Windows: "Painel - carteiras publicas"). Log em %LOCALAPPDATA%\painel-transcricao\carteiras.log
chcp 65001 >nul
cd /d "%~dp0..\.."
echo ==== %date% %time% >> "%LOCALAPPDATA%\painel-transcricao\carteiras.log"
"%LOCALAPPDATA%\painel-transcricao\venv\Scripts\python.exe" -X utf8 tools\carteiras_publicas.py >> "%LOCALAPPDATA%\painel-transcricao\carteiras.log" 2>&1
