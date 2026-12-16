@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
  echo Python 3 is required. Install it from https://www.python.org/downloads/
  pause
  exit /b 1
)
where npm >nul 2>nul
if errorlevel 1 (
  echo Node.js LTS is required. Install it from https://nodejs.org/
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv
call ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
if errorlevel 1 goto failed

if not exist "frontend\node_modules" (
  cd frontend
  call npm install
  if errorlevel 1 goto failed
  cd ..
)
cd frontend
call npm run build
if errorlevel 1 goto failed
cd ..

".venv\Scripts\python.exe" run_desktop.py
if errorlevel 1 goto failed
exit /b 0

:failed
echo.
echo Personal Butler could not start. Review the error above.
pause
exit /b 1
