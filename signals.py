import asyncio, json, os, time
from datetime import datetime, timedelta, timezone
from db import conn
from margen import cuota_est
from model import predict

MIN_PROB = float(os.getenv("MIN_PROB", "0.52"))
MAX_PROB = float(os.getenv("MAX_PROB", "0.80"))
EDGE_MIN = float(os.getenv("EDGE_MIN", "0.0"))
EDGE_MAX = float(os.getenv("EDGE_MAX", "0.50"))
EDGE_MIN_V = float(os.getenv("EDGE_MIN_V", "0.0"))
EDGE_MAX_V = float(os.getenv("EDGE_MAX_V", "0.06"))
LIVE_MEJORA = float(os.getenv("LIVE_MEJORA", "0.10"))
LIVE_MIN = float(os.getenv("LIVE_MIN", "8"))
LIVE_PMIN = float(os.getenv("LIVE_PMIN", "0.60"))
PRE_MAX_ODDS = float(os.getenv('PRE_MAX_ODDS', '1.80'))
LIVE_MIN_ODDS = float(os.getenv('LIVE_MIN_ODDS', '1.80'))
LIVE_MAX_ODDS = float(os.getenv('LIVE_MAX_ODDS', '2.00'))
R_MIN = float(os.getenv("R_MIN", "0.90"))
R_MAX = float(os.getenv("R_MAX", "1.06"))
MAX_MP = float(os.getenv("MAX_MP", "0.93"))
FAIR_MIN = float(os.getenv("FAIR_MIN", "1.25"))
SCAN_MIN = float(os.getenv("SCAN_MIN", "30"))
TOPE = int(os.getenv("TOPE", "6"))
# Precio de salida: Stake abre cada partido 2-4 min antes del inicio (desde el 05/12).
PRE_POLL_SEG = float(os.getenv("PRE_POLL_SEG", "60"))       # cada cuanto se mira la CDN
PRE_VENTANA_MIN = float(os.getenv("PRE_VENTANA_MIN", "6"))  # partidos que empiezan en los proximos N min
PRE_FALTAN_MIN = float(os.getenv("PRE_FALTAN_MIN", "1"))    # sin senal prepartido a menos de N min del inicio
FIX_ARCHIVO = "oddspapi_hoy.json"
DIV_EXCL = set(x.strip() for x in os.getenv("DIV_EXCL", "A12,A18").split(",") if x.strip())

def _div(m):
    return (m["tournament_name"] or "")[11:14]

async def scan():
    with conn() as c:
        now = datetime.now(timezone.utc)
        floor_ = (now + timedelta(minutes=5)).isoformat()
        soon = (now + timedelta(minutes=32)).isoformat()
        pend = c.execute("""SELECT * FROM matches WHERE start_date BETWEEN ? AND ?
                            AND score1 IS NULL AND p1_id<>p2_id""", (floor_, soon)).fetchall()
        cand = []
        for m in pend:
            if _div(m) in DIV_EXCL:
                continue
            pm = predict(c, m)
            for side, p in enumerate([pm, 1 - pm]):
                if not (MIN_PROB <= p <= MAX_PROB):
                    continue
                if 1 / p < FAIR_MIN:
                    continue
                cand.append((p, m, side))
        print("scan", len(pend), len(cand), flush=True)
        cand.sort(key=lambda x: x[1]["start_date"])
        if not cand:
            return
        import vivo2
        _carga_ids(c, ahora=now)
        cerr = c.execute("""SELECT k.match_id, s.sr_id, m.tournament_name, k.mp, m.start_date FROM candidatos k
                            JOIN stake_ids s ON s.match_id = k.match_id
                            JOIN matches m ON m.id = k.match_id
                            WHERE m.start_date BETWEEN ? AND ?""",
                         ((now - timedelta(minutes=45)).isoformat(), now.isoformat())).fetchall()
        for r in cerr:
            if (r["tournament_name"] or "")[11:14] in DIV_EXCL:
                continue
            est = vivo2.estado_cache(r["sr_id"])
            if isinstance(est, dict) and est["disponible"]:
                # En vivo se guarda en mpv: mp es el ultimo precio prepartido (lo escribe _evalua_pre
                # hasta 1 min antes del inicio) y es la referencia de la "mejora" de abajo.
                c.execute("UPDATE candidatos SET mpv=? WHERE match_id=? AND side=0", (est["p1"], r["match_id"]))
                c.execute("UPDATE candidatos SET mpv=? WHERE match_id=? AND side=1", (est["p2"], r["match_id"]))
                m2 = c.execute("SELECT id FROM matches WHERE id=?", (r["match_id"],)).fetchone()
                if m2:
                    for lado, pv, pm in (
                        (0, est["p1"], c.execute("SELECT p_model, mp FROM candidatos WHERE match_id=? AND side=0", (r["match_id"],)).fetchone()),
                        (1, est["p2"], c.execute("SELECT p_model, mp FROM candidatos WHERE match_id=? AND side=1", (r["match_id"],)).fetchone())):
                        if not pm:
                            continue
                        p = pm["p_model"]
                        if not (MIN_PROB <= p <= MAX_PROB) or pv > 0.90:
                            continue
                        if p < LIVE_PMIN:
                            continue
                        pvivo = 1 / pv
                        if pvivo < LIVE_MIN_ODDS or pvivo > LIVE_MAX_ODDS:
                            continue
                        mejora = (pm["mp"] / pv - 1) if pm["mp"] else 9  # contra el precio prepartido de ese lado
                        if mejora < LIVE_MEJORA:
                            continue
                        arrancado = (now - datetime.fromisoformat(r["start_date"].replace("Z", "+00:00"))).total_seconds() / 60
                        if arrancado > LIVE_MIN:
                            continue
                        # El filtro va contra la cuota estimada de Stake (1/pv con su margen), no contra 1/pv.
                        q = cuota_est(pv)
                        e = p * q - 1
                        if e < EDGE_MIN_V or e > EDGE_MAX_V:
                            continue
                        if c.execute("SELECT 1 FROM signals WHERE match_id=? AND side=? AND tipo=1", (r["match_id"], lado)).fetchone():
                            continue
                        cur = c.execute("""INSERT INTO signals(match_id,side,p_model,price,edge,created_at,price_mercado,tipo,cuota_est,edge_est)
                                           VALUES(?,?,?,?,?,?,?,1,?,?)""",
                                        (r["match_id"], lado, p, 1 / p, p * pvivo - 1, now.isoformat(), pvivo, q, e))
                        _lanza_casa(c, cur.lastrowid, r["match_id"], lado, p)
        n_ok = 0
        for p, m, side in cand:
            if n_ok >= TOPE:
                break
            sid = _evalua_pre(c, vivo2, m["id"], side, p, m["start_date"], now)
            if sid:
                n_ok += 1
                _lanza_casa(c, sid, m["id"], side, p)
        c.commit()

def _evalua_pre(c, vivo2, match_id, side, p, inicio, now):
    """Precio prepartido de un candidato: lo guarda en candidatos y, si pasa los filtros,
    crea la senal (tipo 0). Devuelve el id de la senal creada, o False. Lo usan scan() y precio_inicio(),
    que despues lanzan _lanza_casa() para la cuota de la casa espanola."""
    faltan = (vivo2.ts(inicio) - now).total_seconds() / 60
    if faltan < PRE_FALTAN_MIN:
        return False
    fila = c.execute("SELECT sr_id FROM stake_ids WHERE match_id=?", (match_id,)).fetchone()
    mp = None
    if fila:
        est = vivo2.estado_cache(fila["sr_id"])
        if isinstance(est, dict) and est["disponible"]:
            mp = est["p1"] if side == 0 else est["p2"]
    if mp is None:
        prev = c.execute("SELECT mp FROM candidatos WHERE match_id=? AND side=?", (match_id, side)).fetchone()
        if prev and prev["mp"]:
            mp = prev["mp"]
    c.execute("""INSERT INTO candidatos(match_id, side, p_model, mp0, mp, paso, ts)
                 VALUES(?,?,?,?,?,?,?)
                 ON CONFLICT(match_id, side) DO UPDATE SET
                   mp0=COALESCE(mp0, excluded.mp0),
                   mp=COALESCE(excluded.mp, mp), paso=COALESCE(excluded.paso, paso), ts=excluded.ts""",
              (match_id, side, p, mp, mp,
               (None if mp is None else (1 if p / mp <= R_MAX else 0)), now.isoformat()))
    if mp is None or mp > MAX_MP:
        return False
    if p / mp > R_MAX:
        return False
    precio = 1 / mp
    if precio > PRE_MAX_ODDS:
        return False
    # 1/mp no lleva margen: el filtro va contra la cuota estimada de Stake (margen.py).
    q = cuota_est(mp)
    e = p * q - 1
    if e < EDGE_MIN or e > EDGE_MAX:
        return False
    dup = c.execute("""SELECT 1 FROM signals WHERE match_id=? AND side=?
                       AND created_at > ? AND tipo=0""",
                    (match_id, side, (now - timedelta(minutes=60)).isoformat())).fetchone()
    if dup:
        return False
    cur = c.execute("""INSERT INTO signals(match_id,side,p_model,price,edge,created_at,price_mercado,cuota_est,edge_est)
                       VALUES(?,?,?,?,?,?,?,?,?)""",
                    (match_id, side, p, precio, p * precio - 1, now.isoformat(), precio, q, e))
    return cur.lastrowid

# Cuota real de una casa espanola (precio_casa.py), solo registro: la senal ya esta guardada y
# se envia sin esperar; la cuota llega despues con un UPDATE. Las tareas se guardan aqui para que
# el recolector de basura no las cancele a medias (asyncio solo guarda referencias debiles).
_tareas = set()

def _lanza_casa(c, sid, match_id, side, p):
    """Llamar desde codigo async justo tras el INSERT. Hace commit antes de lanzar la tarea para que
    el UPDATE, desde otra conexion, encuentre la fila y no espere al cerrojo de escritura."""
    try:
        c.commit()
        import precio_casa
        if not precio_casa.ACTIVA:  # oddspapi apagado (ver precio_casa.py): ni tarea ni llamada
            return
        k = c.execute("SELECT fixture_id FROM candidatos WHERE match_id=? AND fixture_id IS NOT NULL",
                      (match_id,)).fetchone()
        if k:
            fid = k["fixture_id"]
        else:
            s = c.execute("SELECT sr_id FROM stake_ids WHERE match_id=?", (match_id,)).fetchone()
            fid = precio_casa.fixture_de_sr(s["sr_id"] if s else None)
        t = asyncio.create_task(_rellena_casa(sid, fid, side, p))
        _tareas.add(t)
        t.add_done_callback(_tareas.discard)
    except Exception as e:
        print("precio_casa lanza", type(e).__name__, flush=True)

async def _rellena_casa(sid, fid, side, p):
    try:
        import precio_casa
        datos = await asyncio.to_thread(precio_casa.columnas, fid, side, p)
        def guarda():
            c2 = conn()  # conexion propia: sqlite no comparte conexion entre hilos
            try:
                c2.execute("""UPDATE signals SET price_casa=?, casa=?, cuota_cambiada_en=?, edad_cuota_min=?,
                                                 edge_real=?, casa_http=? WHERE id=?""", datos + (sid,))
                c2.commit()
            finally:
                c2.close()
        await asyncio.to_thread(guarda)
        print("precio_casa senal", sid, datos[1] or "sin cuota", "http", datos[5], flush=True)
    except Exception as e:
        print("precio_casa senal", sid, type(e).__name__, flush=True)

async def loop():
    while True:
        try:
            await scan()
        except Exception as e:
            print("scan", e)
        await asyncio.sleep(SCAN_MIN * 60)


def _fixtures_oddspapi():
    """Partidos de Czech Liga Pro de hoy y manana segun oddspapi /v4/fixtures, con su sr:match.
    Como mucho una llamada por dia UTC, guardada en FIX_ARCHIVO. Si falla, no reintenta hasta el dia
    siguiente: el plan gratuito de oddspapi tiene un cupo fijo de peticiones."""
    import httpx, vivo2
    hoy = datetime.now(timezone.utc).date().isoformat()
    try:
        d = json.load(open(FIX_ARCHIVO, encoding="utf-8"))
        if d.get("dia") == hoy:
            return d.get("fixtures") or []
    except Exception:
        pass
    clave = os.getenv("ODDSPAPI_KEY") or ""
    fx, nota = [], ""
    try:
        manana = (datetime.now(timezone.utc).date() + timedelta(days=1)).isoformat()
        r = httpx.get("https://api.oddspapi.io/v4/fixtures", timeout=40, params={
            "tournamentId": "36349", "from": hoy, "to": manana, "apiKey": clave})
        nota = "http %d" % r.status_code
        datos = r.json() if r.status_code == 200 else []
        for f in datos if isinstance(datos, list) else []:
            if f.get("fixtureId") and f.get("startTime") and f.get("participant1Name") and f.get("participant2Name"):
                fx.append({"sr": vivo2.sr_id(f["fixtureId"]), "fid": f["fixtureId"], "t": f["startTime"],
                           "n1": f["participant1Name"], "n2": f["participant2Name"]})
    except Exception as e:
        nota = type(e).__name__  # nunca str(e): podria llevar la URL con la clave
    json.dump({"dia": hoy, "intento": time.time(), "fixtures": fx}, open(FIX_ARCHIVO, "w", encoding="utf-8"))
    print("oddspapi fixtures:", nota, len(fx), "partidos", flush=True)
    return fx

LIGA_URL = "https://stake.com/es/sports/table-tennis/czech-republic/czech-liga-pro"

def _url_stake(f):
    """URL del partido en Stake a partir del fixture de oddspapi: {inicio en ms}-{apellido-nombre-apellido-nombre}.
    Comprobado contra las URLs que lee ids.py de la pagina (13 de 13 iguales)."""
    import re, unicodedata
    import vivo2
    def slug(n):
        n = unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower().replace(",", "")
        return re.sub(r"[^a-z0-9]+", "-", n).strip("-")
    ms = int(vivo2.ts(f["t"]).timestamp() * 1000)
    return f"{LIGA_URL}/{ms}-{slug(f['n1'])}-{slug(f['n2'])}"

def _sr_previsto(fx, n1, n2, inicio):
    """Fixture de oddspapi del partido: mismos apellidos y hora a menos de 15 min; si hay duda, nada."""
    import vivo2
    clave = frozenset([vivo2.norm(n1.split()[0]), vivo2.norm(n2.split()[0])])
    t = vivo2.ts(inicio)
    hay = [f for f in fx
           if frozenset([vivo2.norm(f["n1"].split(",")[0]), vivo2.norm(f["n2"].split(",")[0])]) == clave
           and abs((vivo2.ts(f["t"]) - t).total_seconds()) <= 900]
    return hay[0] if len(hay) == 1 else None

async def precio_inicio():
    """Cada PRE_POLL_SEG s: candidatos que empiezan en los proximos PRE_VENTANA_MIN min.
    Si aun no tienen id de Stake, prueba el sr:match de oddspapi en la CDN; en cuanto hay precio,
    guarda el id en stake_ids (Stake ya ha abierto el partido) y evalua la senal prepartido."""
    import vivo2
    while True:
        try:
            now = datetime.now(timezone.utc)
            with conn() as c:
                filas = c.execute("""SELECT k.match_id, k.side, k.p_model, m.start_date, m.tournament_name,
                                            a.name n1, b.name n2
                                     FROM candidatos k JOIN matches m ON m.id = k.match_id
                                     JOIN players a ON a.id = m.p1_id JOIN players b ON b.id = m.p2_id
                                     WHERE m.start_date BETWEEN ? AND ?""",
                                  (now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                   (now + timedelta(minutes=PRE_VENTANA_MIN)).strftime("%Y-%m-%dT%H:%M:%SZ"))).fetchall()
                fx = await asyncio.to_thread(_fixtures_oddspapi) if filas else []
                for r in filas:
                    if _div(r) in DIV_EXCL:
                        continue
                    if not c.execute("SELECT 1 FROM stake_ids WHERE match_id=?", (r["match_id"],)).fetchone():
                        f = _sr_previsto(fx, r["n1"], r["n2"], r["start_date"])
                        if not f:
                            continue
                        sr = f["sr"]
                        if f.get("fid"):  # lo lee _lanza_casa() al crear la senal (la cache del dia puede no traerlo)
                            c.execute("UPDATE candidatos SET fixture_id=? WHERE match_id=?", (f["fid"], r["match_id"]))
                        est = await asyncio.to_thread(vivo2.estado_cache, sr)
                        if not isinstance(est, dict):
                            continue
                        # La URL se monta ya: ids.py solo la encuentra en la pagina con el partido empezado
                        c.execute("""INSERT INTO stake_ids(match_id, sr_id, visto, url) VALUES(?,?,?,?)
                                     ON CONFLICT(match_id) DO NOTHING""", (r["match_id"], sr, now.isoformat(), _url_stake(f)))
                        faltan = (vivo2.ts(r["start_date"]) - now).total_seconds() / 60
                        print("precio en CDN", r["match_id"], "sr", sr, "a", round(faltan, 1), "min del inicio,",
                              "disponible" if est["disponible"] else "no disponible", flush=True)
                    await asyncio.to_thread(vivo2.estado_cache, c.execute(
                        "SELECT sr_id FROM stake_ids WHERE match_id=?", (r["match_id"],)).fetchone()["sr_id"])
                    sid = _evalua_pre(c, vivo2, r["match_id"], r["side"], r["p_model"], r["start_date"], now)
                    if sid:
                        _lanza_casa(c, sid, r["match_id"], r["side"], r["p_model"])
                c.commit()
        except Exception as e:
            print("precio_inicio", type(e).__name__, e, flush=True)
        await asyncio.sleep(PRE_POLL_SEG)

def _carga_ids(c, ahora):
    # Las tablas stake_ids y candidatos las crea db.init(), que bot.py llama al arrancar.
    c.execute("DELETE FROM stake_ids WHERE visto < ?",
              ((ahora - timedelta(hours=6)).isoformat(),))
    c.commit()
    print("ids disponibles:", c.execute("SELECT COUNT(*) FROM stake_ids").fetchone()[0], flush=True)












