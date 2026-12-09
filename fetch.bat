@echo off
"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --headless=new --disable-gpu --user-agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36" --virtual-time-budget=20000 --dump-dom https://stake.com/es/sports/table-tennis > C:\pingpong\pagina.html 2>nul
