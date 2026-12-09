import os, re, time, ctypes, arregla
from datetime import datetime, timedelta, timezone
import httpx
from db import conn
from stoken import leer_token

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

# El bot escribe en bot.log en cada escaneo (SCAN_MIN, 5 min). No se mira la
# linea de comandos del proceso: si el bot corre elevado y vigia no, Windows
# la devuelve vacia y daba falsas alarmas "bot.py no aparece".
BOT_LOG_MAX = 20 * 60

def bot_log_edad():
    try:
        return time.time() - os.path.getmtime("bot.log")
    except Exception:
        return None

IDS_AVISO_CADA = 24 * 3600  # segundos entre avisos de "Stake vuelve a publicar con antelacion"

fallos = []
info = []  # lineas solo informativas para vigia.log
if not supervisor_vivo():
    fallos.append("supervisor caido (reinicia.py), guardia lo relanzara")
edad = bot_log_edad()
if edad is None:
    fallos.append("sin bot.log")
elif edad > BOT_LOG_MAX:
    fallos.append("bot.log sin escribir hace " + str(int(edad // 60)) + " min")
try:
    exp = int(re.search(r"(?:^|~)exp=(\d+)", leer_token()).group(1))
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
try:
    # Desde el 05/12 Stake publica cada partido de Czech Liga Pro solo 2-3 min antes de
    # empezar, y la CDN no tiene probabilidades hasta entonces: no hay ids ni precio
    # prepartido y no es un fallo nuestro (ver commit). Se vigila lo contrario: si vuelve a
    # haber ids de partidos que empiezan en mas de 15 min, avisar para reactivar lo prepartido.
    a = datetime.now(timezone.utc)
    rango = ((a + timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%SZ"),
             (a + timedelta(minutes=60)).strftime("%Y-%m-%dT%H:%M:%SZ"))
    con_id = c.execute("""SELECT COUNT(*) FROM stake_ids s JOIN matches m ON m.id = s.match_id
                          WHERE m.start_date BETWEEN ? AND ?""", rango).fetchone()[0]
    if con_id > 0:
        msg = "Stake vuelve a publicar con antelacion: %d partidos con id a mas de 15 min de empezar" % con_id
        # Es una buena noticia, no un fallo: mensaje aparte, como mucho 1 vez al dia.
        try:
            ultimo = float(open("vigia.ids").read())
        except Exception:
            ultimo = 0.0
        if time.time() - ultimo >= IDS_AVISO_CADA:
            avisa("VIGIA (info): " + msg)
            open("vigia.ids", "w").write(str(time.time()))
        info.append(msg)
except Exception as e:
    fallos.append("no pude comprobar ids prepartido (" + type(e).__name__ + ")")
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
if info:
    print(hora, "  info:", "; ".join(info), flush=True)
