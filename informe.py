import re, httpx
from datetime import datetime, timezone
from db import conn

STAKE = 50.0

def cred():
    tok = chat = None
    for line in open(".env"):
        if "=" not in line or line.strip().startswith("#"): continue
        k, v = line.strip().split("=", 1)
        if re.fullmatch(r"\d+:[A-Za-z0-9_-]{30,}", v): tok = v
        elif re.fullmatch(r"-?\d{8,12}", v) and "CHAT" in k.upper(): chat = v
    return tok, chat

c = conn()
hoy = datetime.now(timezone.utc).date().isoformat()

def filas(desde):
    return c.execute("""SELECT s.side, MIN(s.price) price, m.score1 s1, m.score2 s2,
                               m.start_date, a.name n1, b.name n2
                        FROM signals s JOIN matches m ON m.id=s.match_id
                        JOIN players a ON a.id=m.p1_id JOIN players b ON b.id=m.p2_id
                        WHERE m.start_date >= ?
                        GROUP BY s.match_id, s.side
                        ORDER BY m.start_date""", (desde,)).fetchall()

def resumen(f, etiqueta):
    g = p = pend = 0; b = 0.0
    for r in f:
        if r["s1"] is None: pend += 1; continue
        gano = (r["side"] == 0 and r["s1"] > r["s2"]) or (r["side"] == 1 and r["s2"] > r["s1"])
        if gano: g += 1; b += STAKE * (r["price"] * 1.01 - 1)
        else: p += 1; b -= STAKE
    t = g + p
    roi = (b / (t * STAKE) * 100) if t else 0.0
    return f"{etiqueta}: {g}G / {p}P / {pend} pend.   {b:+.0f} EUR   ROI {roi:+.1f}%"

hoy_f = filas(hoy)
lineas = [f"<b>INFORME {hoy}</b> (stake {STAKE:.0f} EUR)",
          resumen(hoy_f, "Hoy"), resumen(filas("2000-01-01"), "Total historico")]
det = []
for r in hoy_f:
    if r["s1"] is None: continue
    pick = r["n1"] if r["side"] == 0 else r["n2"]
    gano = (r["side"] == 0 and r["s1"] > r["s2"]) or (r["side"] == 1 and r["s2"] > r["s1"])
    eur = STAKE * (r["price"] * 1.01 - 1) if gano else -STAKE
    det.append(f'{r["start_date"][11:16]} {pick} {"OK" if gano else "X"} {r["s1"]}-{r["s2"]} {eur:+.0f}')
txt = "\n".join(lineas) + "\n\n" + "\n".join(det)
print(txt)

tok, chat = cred()
if tok and chat:
    try:
        httpx.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                   json={"chat_id": chat, "text": txt, "parse_mode": "HTML"}, timeout=30)
        print("\nenviado")
    except Exception as e:
        print("\nfallo envio:", e)
else:
    print("\nsin credenciales, solo consola")
