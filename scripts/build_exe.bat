@echo off
setlocal
cd /d "%~dp0\.."

set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"

"%PY%" -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo Installing pyinstaller...
    "%PY%" -m pip install pyinstaller
)

"%PY%" -m PyInstaller --noconfirm --noconsole --onefile --name Lirikin --icon assets\lirikin.ico --collect-data pykakasi --paths src src\main.py
if errorlevel 1 (
    echo Build failed.
    exit /b 1
)

echo Build succeeded: dist\Lirikin.exe
endlocal
