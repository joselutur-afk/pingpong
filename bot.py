import asyncio, os, httpx, html
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from db import conn, init

load_dotenv()
TOK = os.getenv("TELEGRAM_TOKEN")
CHAT = os.getenv("TELEGRAM_CHAT_ID")
API = f"https://api.telegram.org/bot{TOK}"
BOTON = "\U0001F4CA Informe 24h"
TECLADO = {"keyboard": [[{"text": BOTON}]], "resize_keyboard": True, "is_persistent": True}

async def call(cl, method, **kw):
    r = await cl.post(f"{API}/{method}", json=kw, timeout=60)
    d = r.json()
    if not d.get("ok"):
        print("TG", method, d, flush=True)
    return d

async def send(cl, text, **kw):
    return await call(cl, "sendMessage", chat_id=CHAT, text=text,
                      parse_mode="HTML", disable_web_page_preview=True, **kw)

def form_str(c, pid):
    rows = c.execute("""SELECT p1_id,score1,score2 FROM matches
                        WHERE (p1_id=? OR p2_id=?) AND score1 IS NOT NULL
                        ORDER BY start_date DESC LIMIT 5""", (pid, pid)).fetchall()
    return "".join("V" if (r["p1_id"] == pid) == (r["score1"] > r["score2"]) else "D"
                   for r in rows) or "-"

def h2h(c, a, b):
    r = c.execute("""SELECT COUNT(*) n,
                            SUM(p1_id=? AND score1>score2) + SUM(p2_id=? AND score2>score1) w
                     FROM matches WHERE ((p1_id=? AND p2_id=?) OR (p1_id=? AND p2_id=?))
                       AND score1 IS NOT NULL""", (a, a, a, b, b, a)).fetchone()
    return r["n"] or 0, r["w"] or 0

def fmt(sig):
    with conn() as c:
        m = c.execute("SELECT * FROM matches WHERE id=?", (sig["match_id"],)).fetchone()
        n1 = c.execute("SELECT name FROM players WHERE id=?", (m["p1_id"],)).fetchone()["name"]
        n2 = c.execute("SELECT name FROM players WHERE id=?", (m["p2_id"],)).fetchone()["name"]
        r1 = c.execute("SELECT rating FROM players WHERE id=?", (m["p1_id"],)).fetchone()["rating"]
        r2 = c.execute("SELECT rating FROM players WHERE id=?", (m["p2_id"],)).fetchone()["rating"]
        f1, f2 = form_str(c, m["p1_id"]), form_str(c, m["p2_id"])
        n, w = h2h(c, m["p1_id"], m["p2_id"])
        u = c.execute("SELECT url FROM stake_ids WHERE match_id=?", (sig["match_id"],)).fetchone()
        enlace = (u["url"] if u and u["url"] else "https://stake.com/es/sports/table-tennis/czech-republic/czech-liga-pro")
    pick = n1 if sig["side"] == 0 else n2
    pick_id = m["p1_id"] if sig["side"] == 0 else m["p2_id"]
    start = datetime.fromisoformat(m["start_date"].replace("Z", "+00:00"))
    mins = int((start - datetime.now(timezone.utc)).total_seconds() // 60)
    try:
        from zoneinfo import ZoneInfo
        local = start.astimezone(ZoneInfo("Europe/Madrid"))
    except Exception:
        local = start.astimezone(timezone(timedelta(hours=1)))
    L = ["<b>SEÑAL</b>",
         f"PICK: <b>{html.escape(pick)}</b>",
         f"{html.escape(n1)} vs {html.escape(n2)}",
         html.escape(m["tournament_name"])]
    if sig["tipo"]:
        L[0] = "<b>SEÑAL EN VIVO</b>"
    if r1 and r2:
        L.append(f"Rating: {r1:.0f} vs {r2:.0f}")
    if n:
        L.append(f"H2H: {n} partidos, {w}-{n-w}")
    L += [f"Forma 5: {f1} / {f2}",
          f"Modelo <b>{sig['p_model']*100:.1f}%</b>",
          f"<b>Solo si Stake paga {sig['price']*1.01:.2f} o mas</b>",
          (f"Empieza {local.strftime('%d/%m %H:%M')} hora española (en {mins} min)" if mins >= 0
           else f"Empezó {local.strftime('%d/%m %H:%M')} hora española (hace {-mins} min)"),
          f'<a href="{enlace}">Stake</a> - '
          f'<a href="https://tt.league-pro.com/en/players/{pick_id}">ficha {html.escape(pick)}</a>']
    return "\n".join(L)

async def dispatcher(cl):
    while True:
        try:
            with conn() as c:
                pend = c.execute("SELECT * FROM signals WHERE sent=0 ORDER BY id LIMIT 20").fetchall()
            for s in pend:
                await send(cl, fmt(s))
                with conn() as c:
                    c.execute("UPDATE signals SET sent=1 WHERE id=?", (s["id"],)); c.commit()
                await asyncio.sleep(1.5)
        except Exception as e:
            print("disp", e)
        await asyncio.sleep(20)

async def informe_24h(cl):
    # Informe bajo demanda: ventana movil de 24 h desde ahora (no usa INFORME_DESDE).
    # Mismo formato que el diario (informe.py); el informe programado de las 20:00 no cambia.
    try:
        from informe import genera
        txt = await asyncio.to_thread(genera, True)
    except Exception as e:
        print("informe 24h: error", type(e).__name__, e, flush=True)
        await send(cl, "No se pudo generar el informe.", reply_markup=TECLADO)
        return
    d = await send(cl, txt, reply_markup=TECLADO)
    print("informe 24h:", "enviado" if d.get("ok") else "fallo al enviar", flush=True)

async def atiende(cl, msg):
    # Solo se responde al chat de TELEGRAM_CHAT_ID; el resto se ignora.
    if not CHAT or str((msg.get("chat") or {}).get("id")) != str(CHAT):
        print("poll: mensaje de otro chat ignorado", flush=True)
        return
    txt = (msg.get("text") or "").strip()
    cmd = txt.split()[0].split("@")[0] if txt.startswith("/") else ""
    if cmd == "/start":
        await send(cl, "Bot activo.", reply_markup=TECLADO)
    elif cmd == "/stats":
        with conn() as c:
            n = c.execute("SELECT COUNT(*) n FROM signals").fetchone()["n"]
        await send(cl, f"Señales emitidas: {n}", reply_markup=TECLADO)
    elif cmd == "/informe" or txt == BOTON:
        await informe_24h(cl)

async def poll(cl):
    off = 0
    while True:
        try:
            r = await call(cl, "getUpdates", offset=off, timeout=25)
            for u in r.get("result", []):
                off = u["update_id"] + 1
                if u.get("message"):
                    await atiende(cl, u["message"])
        except Exception as e:
            print("poll", e)
            await asyncio.sleep(3)

async def main():
    init()
    from signals import loop as scan_loop, precio_inicio
    async with httpx.AsyncClient(timeout=60) as cl:
        await asyncio.gather(scan_loop(), precio_inicio(), dispatcher(cl), poll(cl))

if __name__ == "__main__":
    asyncio.run(main())


