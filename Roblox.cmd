@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set PYTHONUTF8=1
where py.exe >nul 2>nul
if not errorlevel 1 goto launcher
where python.exe >nul 2>nul
if errorlevel 1 goto missing
set "runner=python"
goto run
:launcher
set "runner=py -3"
:run
if "%~1"=="" goto doctor
if /i "%~1"=="install" goto install
%runner% -X utf8 harness.py %*
exit /b %errorlevel%
:doctor
%runner% -X utf8 harness.py doctor
if errorlevel 1 echo Revisa los requisitos. Usa Roblox.cmd install para preparar herramientas locales.
pause
exit /b
:install
%runner% -X utf8 harness.py setup || exit /b 1
%runner% -X utf8 harness.py doctor || exit /b 1
%runner% -X utf8 harness.py verify
exit /b %errorlevel%
:missing
echo Instala Python 3.10 o posterior desde https://www.python.org/downloads/windows/
pause
exit /b 2
