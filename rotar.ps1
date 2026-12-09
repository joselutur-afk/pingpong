Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
  Where-Object { $_.CommandLine -like '*bot.py*' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep 3
if (Test-Path "C:\pingpong\bot.log") { Move-Item "C:\pingpong\bot.log" "C:\pingpong\bot.prev.log" -Force }
Start-Process -FilePath "C:\pingpong\venv\Scripts\python.exe" -ArgumentList "bot.py" -WorkingDirectory "C:\pingpong" -RedirectStandardOutput "C:\pingpong\bot.log" -RedirectStandardError "C:\pingpong\bot.err" -WindowStyle Hidden

Set-Location C:\pingpong
& .\venv\Scripts\python.exe .\respaldo.py >> C:\pingpong\respaldo.log
