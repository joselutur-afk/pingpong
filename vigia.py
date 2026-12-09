import os, time, subprocess, ctypes, arregla
import httpx
from db import conn

def env(k):
    for line in open(".env", encoding="utf-8"):
        if line.startswith(k + "="):
            return line.strip().split("=", 1)[1]
    return None

TOK = env("TELEGRAM_TOKEN")
CHAT = env("TELEGRAM_CHAT_ID")

def avisa(t):
    try:
        httpx.post("https://api.telegram.org/bot" + TOK + "/sendMessage", json={"chat_id": CHAT, "text": t}, timeout=20)
    except Exception:
        pass

def ultima_ok():
    try:
        for line in reversed(open('fetch.log', encoding='utf-8', errors='replace').read().splitlines()):
            if line.strip():
                return 'http 200' in line
    except Exception:
        return False
    return False

def supervisor_vivo():
    # Mismo mutex que crea reinicia.py: si existe, el supervisor esta corriendo.
    # vigia no relanza nada; de eso se encargan guardia.cmd -> reinicia.py.
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    h = k.OpenMutexW(0x00100000, False, "Global\\PingpongSupervisor")  # SYNCHRONIZE
    if h:
        k.CloseHandle(h)
        return True
    return ctypes.get_last_error() == 5  # acceso denegado: existe pero es de otro contexto

diag = []  # detalle crudo del conteo, solo para el log

def cuenta_bot():
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*bot.py*' }).Count"], capture_output=True, text=True, timeout=90)
        diag.append("rc=%s out=%r err=%r" % (r.returncode, r.stdout.strip()[:80], r.stderr.strip()[:200]))
        return r.stdout.strip()
    except Exception as e:
        diag.append("excepcion " + repr(e)[:200])
        return "error " + type(e).__name__

def diag_python():
    # cuantos python.exe ve este contexto y cuantos sin CommandLine visible
    try:
        return subprocess.run(["powershell", "-NoProfile", "-Command", "$p = @(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\"); '{0} python, {1} sin CommandLine' -f $p.Count, @($p | Where-Object { -not $_.CommandLine }).Count"], capture_output=True, text=True, timeout=90).stdout.strip()
    except Exception as e:
        return "diag fallo " + type(e).__name__

fallos = []
if not supervisor_vivo():
    fallos.append("supervisor caido (reinicia.py), guardia lo relanzara")
sal = cuenta_bot()
if sal == "0":
    time.sleep(15)  # reinicia.py relanza bot.py a los 5 s de una caida
    sal = cuenta_bot()
try:
    if int(sal) < 1:
        fallos.append("bot.py no aparece")
except ValueError:
    fallos.append("no pude contar el bot (" + sal[:80] + ")")
try:
    t = open("stake.tok").read().strip()
    exp = int(t.split("~")[0].split("=")[1])
    h = (exp - time.time()) / 3600
    if h < 3:
        fallos.append("token con " + str(round(h, 1)) + " h")
except Exception:
    fallos.append("token ilegible")
try:
    m = os.path.getmtime("fetch.log")
    if time.time() - m > 1200:
        fallos.append("fetch parado")
except Exception:
    fallos.append("sin fetch.log")
try:
    c = conn()
    n = c.execute("SELECT COUNT(*) FROM stake_ids").fetchone()[0]
    if n < 1 and ultima_ok():
        fallos.append("sin ids")
except Exception:
    fallos.append("base no responde")
ult = open("fetch.log", encoding="utf-8", errors="replace").read().splitlines()
ult = [x for x in ult if x.strip()][-1]
if "http 200" not in ult and time.time() - os.path.getmtime("pagina.html") > 2400:
    fallos.append("fetch sin exito")
    arregla.perfiles()
hora = time.strftime("%Y-%m-%d %H:%M:%S")
if fallos:
    avisa("VIGIA: " + "; ".join(fallos))
    print(hora, "; ".join(fallos), flush=True)
else:
    print(hora, "ok", flush=True)
if any("bot" in f for f in fallos):
    print(hora, "  conteo:", " | ".join(diag), "|", diag_python(), flush=True)
