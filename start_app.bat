@echo off
setlocal
cd /d %~dp0

set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
	set "PYTHON=python"
	%PYTHON% --version >nul 2>&1
	if errorlevel 1 (
		set "PYTHON=py -3"
	)
)

start "Offline Translation MVP" %PYTHON% -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
ping 127.0.0.1 -n 3 >nul
start "" "%~dp0frontend\index.html"
