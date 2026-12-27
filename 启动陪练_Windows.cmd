@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
    where python >nul 2>&1
    if errorlevel 1 (
        echo Python 3.10+ is required. Install Python and add it to PATH.
        pause
        exit /b 1
    )
    if "%~1"=="" (
        python -B -X utf8 start.py --interactive
    ) else (
        python -B -X utf8 start.py %*
    )
) else (
    if "%~1"=="" (
        py -3 -B -X utf8 start.py --interactive
    ) else (
        py -3 -B -X utf8 start.py %*
    )
)
if errorlevel 1 (
    pause
    exit /b 1
)
