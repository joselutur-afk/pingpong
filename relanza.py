import time, subprocess

def re():
    try:
        ts, n = open("vigia.rel").read().split()
        ts, n = float(ts), int(n)
    except Exception:
        ts, n = time.time(), 0
    if time.time() - ts > 3600:
        ts, n = time.time(), 0
    if n >= 3:
        return
    open("vigia.rel", "w").write(str(ts) + " " + str(n + 1))
    try:
        subprocess.run(["powershell","-NoProfile","-Command",r"Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine='cmd.exe /c C:\pingpong\bot.cmd'}"], capture_output=True)
    except Exception:
        pass
