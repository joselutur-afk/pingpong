@echo off
rem Reinicio manual del bot: para supervisor (reinicia.py, mutex Global\PingpongSupervisor) y bot.py,
rem comprueba que no queda ninguno, apunta el reinicio en bot.log y relanza el supervisor como guardia.cmd.
rem No borra nada ni toca la base.
cd /d C:\pingpong

echo Parando supervisor y bot...
rem Primero el supervisor, para que no relance el bot; despues el bot.
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*reinicia.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -EA 0 }"
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*bot.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -EA 0 }"

powershell -NoProfile -Command "Start-Sleep -Seconds 5"

powershell -NoProfile -Command "$v = @(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*reinicia.py*' -or $_.CommandLine -like '*bot.py*' }); if ($v.Count) { $v | ForEach-Object { Write-Host ('SIGUE VIVO pid {0}: {1}' -f $_.ProcessId, $_.CommandLine) }; exit 1 } else { Write-Host 'Ningun proceso del bot vivo.' }"
if errorlevel 1 (
    echo ERROR: quedan procesos del bot. No se relanza. Revisa y vuelve a ejecutar.
    exit /b 1
)

powershell -NoProfile -Command "Add-Content -Path 'C:\pingpong\bot.log' -Value ('--- reinicio manual {0} ---' -f (Get-Date -Format 'HH:mm'))"

echo Relanzando supervisor...
powershell -NoProfile -Command "Start-Process -FilePath 'C:\pingpong\venv\Scripts\python.exe' -ArgumentList 'reinicia.py' -WorkingDirectory 'C:\pingpong' -WindowStyle Hidden"

powershell -NoProfile -Command "Start-Sleep -Seconds 10"
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*reinicia.py*' -or $_.CommandLine -like '*bot.py*' } | ForEach-Object { Write-Host ('vivo pid {0}: {1}' -f $_.ProcessId, $_.CommandLine) }"
echo Ultimas lineas de bot.log:
powershell -NoProfile -Command "Get-Content 'C:\pingpong\bot.log' -Tail 5"
