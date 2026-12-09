import os, time, sqlite3, datetime as d, httpx
from dotenv import load_dotenv
load_dotenv()
def mf(p):
    try: return (time.time() - os.path.getmtime(p)) / 60
    except Exception: return None
def th():
    try: return (int(open("stake.tok").read().split("~")[0].split("=")[1]) - time.time()) / 3600
    except Exception: return None
def ids():
    try:
        c = sqlite3.connect("data.db", timeout=15)
        n = c.execute("SELECT COUNT(*) FROM stake_ids WHERE visto > ?", ((d.datetime.now(d.timezone.utc) - d.timedelta(hours=2)).isoformat(),)).fetchone()[0]
        c.close()
        return n
    except Exception: return None
f = []
b = mf("bot.out")
if b is None or b > 15: f.append("bot parado " + str(round(b,1)))
h = th()
if h is None or h < 3: f.append("token " + str(round(h,1)))
w = mf("fetch.log")
if w is None or w > 20: f.append("fetch parado " + str(round(w,1)))
n = ids()
if n == 0 or n is None: f.append("ids " + str(n))
if f:
    try:
        httpx.post("https://api.telegram.org/bot" + os.getenv("TELEGRAM_TOKEN") + "/sendMessage", json={"chat_id": os.getenv("TELEGRAM_CHAT_ID"), "text": "ALERTA bot: " + " | ".join(f)}, timeout=20)
    except Exception: pass
print("fallos:", f)
