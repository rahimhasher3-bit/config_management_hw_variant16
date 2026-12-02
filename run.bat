@echo off
where python >nul 2>nul
if errorlevel 1 (
    py -3 "%~dp0src\main.py" %*
) else (
    python "%~dp0src\main.py" %*
)
exit /b %errorlevel%
