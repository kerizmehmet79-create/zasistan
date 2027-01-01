REM Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
REM Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
@echo off
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" start "" ".venv\Scripts\pythonw.exe" zasistan.py gui
if not exist ".venv\Scripts\pythonw.exe" (
  echo Once kurulumu calistirin: install.bat
  pause
)
