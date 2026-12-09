@echo off
cd /d C:\pingpong
if exist vigia.log for %%A in (vigia.log) do if %%~zA GTR 2000000 del vigia.log
venv\Scripts\python.exe vigia.py >> vigia.log 2>&1
