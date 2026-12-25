@echo off
setlocal
cd /d "%~dp0\.."

python -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo Installing pyinstaller...
    python -m pip install pyinstaller
)

python -m PyInstaller --noconfirm --noconsole --onefile --name Lirikin --collect-data pykakasi --paths src src\main.py
if errorlevel 1 (
    echo Build failed.
    exit /b 1
)

echo Build succeeded: dist\Lirikin.exe
endlocal
