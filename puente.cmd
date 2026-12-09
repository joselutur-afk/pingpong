@echo off
cd /d C:\pingpong
powershell -NoProfile -Command "$p = Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*puente.py*' }; if ($p) { exit 1 }"
if errorlevel 1 exit /b
start "" /min cmd /c "venv\Scripts\python.exe puente.py >> puente.log 2>> puente.err"
cloudflared.exe tunnel --url http://127.0.0.1:8765 >> tunnel.log 2>> tunnel.err
