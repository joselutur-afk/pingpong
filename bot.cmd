@echo off
cd /d C:\pingpong
powershell -NoProfile -Command "$p = Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*bot.py*' }; if ($p) { exit 1 }"
if errorlevel 1 exit /b
:loop
venv\Scripts\python.exe bot.py >> bot.log 2>&1
timeout /t 5 /nobreak >nul
goto loop