import ctypes, subprocess, sys, time

LOG_PATH = r"C:\pingpong\bot.log"

def mutex_unico(nombre):
    h = ctypes.windll.kernel32.CreateMutexW(None, False, "Global\\" + nombre)
    if not h:
        raise OSError("CreateMutexW fallo")
    if ctypes.windll.kernel32.GetLastError() == 183:
        return None
    return h

f = open(LOG_PATH, "a", buffering=1)
if sys.stdout is None:
    sys.stdout = f
if sys.stderr is None:
    sys.stderr = f

_mutex = mutex_unico("PingpongSupervisor")
if _mutex is None:
    print("ya vivo (mutex)", flush=True)
    sys.exit(0)

print("arrancado", flush=True)
while True:
    subprocess.run([r"C:\pingpong\venv\Scripts\python.exe", r"C:\pingpong\bot.py"], cwd=r"C:\pingpong", stdout=f, stderr=f)
    time.sleep(5)
