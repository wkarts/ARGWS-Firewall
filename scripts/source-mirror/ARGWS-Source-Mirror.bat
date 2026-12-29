@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0ARGWS-Source-Mirror.ps1" %*
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" echo Processo terminou com codigo %RESULT%.
exit /b %RESULT%
