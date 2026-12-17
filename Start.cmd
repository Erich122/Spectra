@echo off
cd /d "%~dp0"
python -B spectra.py
if errorlevel 1 pause
