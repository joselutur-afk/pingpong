@echo off
cd /d C:\pingpong
venv\Scripts\python.exe backfill.py >> ingesta.log 2>&1
venv\Scripts\python.exe upd.py >> ingesta.log 2>&1
