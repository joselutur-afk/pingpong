@echo off
cd /d C:\pingpong
powershell -NoProfile -Command "$p = Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*fetch.py*' }; if ($p) { exit 1 }"
if errorlevel 1 exit /b
if exist fetch.log for %%F in (fetch.log) do if %%~zF GTR 2000000 del fetch.log
if exist ids.log for %%F in (ids.log) do if %%~zF GTR 2000000 del ids.log
venv\Scripts\python.exe fetch.py pagina.html >> fetch.log 2>&1
venv\Scripts\python.exe ids.py >> ids.log 2>&1
