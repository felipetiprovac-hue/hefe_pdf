@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\auto_run.ps1" %*
if errorlevel 1 (
    echo.
    echo Nao foi possivel iniciar o HEFE PDF.
    pause
)
endlocal
