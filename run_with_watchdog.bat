@echo off
cd /d "%~dp0"
start "Tour Booking Watchdog" "%~dp0venv\Scripts\python.exe" watchdog.py
