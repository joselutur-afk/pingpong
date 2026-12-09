@echo off
cd /d C:\pingpong
powershell -NoProfile -Command "Start-Process -FilePath 'C:\pingpong\venv\Scripts\python.exe' -ArgumentList 'reinicia.py' -WorkingDirectory 'C:\pingpong' -WindowStyle Hidden"