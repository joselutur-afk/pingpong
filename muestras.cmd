@echo off
cd /d C:\pingpong
venv\Scripts\python.exe -X utf8 muestras.py 10:00 >> muestras.log 2>&1
