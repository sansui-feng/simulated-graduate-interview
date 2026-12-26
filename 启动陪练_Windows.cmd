@echo off
setlocal
cd /d "%~dp0"
py -3 -B -X utf8 start.py
if errorlevel 1 pause
