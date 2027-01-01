REM Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
REM Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
title Zasistan B1 - Kurulum
cd /d "%~dp0"
echo === Zasistan B1 kurulumu ===
echo Python 3.13 araniyor...
py -3.13 -m venv .venv 2>nul || py -3.12 -m venv .venv 2>nul || python -m venv .venv
if errorlevel 1 (
  echo HATA: Python bulunamadi. Python 3.12/3.13 kurulu olmali: https://www.python.org/downloads/
  pause
  exit /b 1
)
echo Paketler kuruluyor (internet gerekir, ilk seferde biraz surer)...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo HATA: paket kurulumu basarisiz. Internet baglantisini kontrol edin.
  pause
  exit /b 1
)
echo.
echo Whisper modeli indiriliyor (kucuk model, ~260 MB)...
".venv\Scripts\python.exe" tools\download_whisper.py --small
echo.
echo Piper Turkce sesi indiriliyor (~63 MB)...
".venv\Scripts\python.exe" tools\download_piper.py
echo.
echo === Kontrol ===
".venv\Scripts\python.exe" zasistan.py check
echo.
echo Kurulum tamam. baslat.bat ile uygulamayi acin.
echo Ipucu: Buyuk (Turbo) Whisper icin: .venv\Scripts\python.exe tools\download_whisper.py --turbo
echo Beyin modeli: Ayarlar bolumunden LM Studio ya da API adresi girebilirsiniz.
pause
