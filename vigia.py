import os, time, subprocess, relanza, arregla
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

fallos = []
sal = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*bot.py*' }).Count"], capture_output=True, text=True, timeout=90).stdout.strip()
try:
    if int(sal) < 1:
        fallos.append("bot caido"); relanza.re()
except Exception:
    fallos.append("no pude contar el bot")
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
if fallos:
    avisa("VIGIA: " + "; ".join(fallos))
    print("; ".join(fallos))
else:
    print("ok")
