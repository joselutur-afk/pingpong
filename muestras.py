# Recolector aparte (no lo usa el bot): cada 15 s lee en la pagina de la Czech Liga Pro de Stake
# las cuotas de los partidos aun no empezados y, en el mismo segundo, la probabilidad de la CDN
# (vivo2.estado, la misma que lee precio_inicio). Guarda el par en muestras.csv.
# Solo lee data.db (modo ro). Navegador sin perfil: no usa edgeprofile ni la sesion de Stake.
# Uso: python muestras.py [HH:MM de parada, por defecto 10:00]
import csv, json, os, re, sqlite3, sys, time, traceback
from datetime import datetime, timezone
import vivo2
from playwright.sync_api import sync_playwright

LIGA = "https://stake.com/es/sports/table-tennis/czech-republic/czech-liga-pro"
CSV = "muestras.csv"
CADA = 15          # segundos entre lecturas
RECARGA = 180      # segundos entre recargas de la pagina
PARA = sys.argv[1] if len(sys.argv) > 1 else "10:00"
CAMPOS = ["hora_utc", "faltan_min", "match_id", "sr", "n1", "n2", "cuota1", "cuota2",
          "p1", "p2", "cdn_disponible", "cdn_actualizado", "candidato", "href"]

LEE = """() => [...document.querySelectorAll('[data-testid="fixture-preview"]')].map(b => ({
    vivo: /En vivo/i.test(b.innerText),
    href: (b.querySelector('a[href*="czech-liga-pro/"]') || {}).href || '',
    out: [...b.querySelectorAll('[data-testid="fixture-outcome"]')].map(o => ({
        n: o.getAttribute('aria-label'),
        q: ((o.querySelector('[data-testid="fixture-odds"]') || {}).innerText || '').trim()}))
}))"""

def log(*a):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)

def ape(n):
    return vivo2.norm((n or "").replace(",", " ").split()[0]) if n else ""

_fx = {"t": 0, "lista": []}

def fixtures_oddspapi():
    """Partidos de oddspapi con su sr:match. Pide /v4/fixtures (hoy y manana) como mucho cada 30 min:
    el oddspapi_hoy.json del bot se baja una vez al dia y no trae los partidos anadidos despues."""
    if time.time() - _fx["t"] > 1800:
        _fx["t"] = time.time()
        try:
            import httpx
            from datetime import timedelta
            from dotenv import load_dotenv
            load_dotenv()
            hoy = datetime.now(timezone.utc).date()
            r = httpx.get("https://api.oddspapi.io/v4/fixtures", timeout=40, params={
                "tournamentId": "36349", "from": hoy.isoformat(),
                "to": (hoy + timedelta(days=1)).isoformat(), "apiKey": os.getenv("ODDSPAPI_KEY") or ""})
            if r.status_code == 200:
                _fx["lista"] = [{"sr": vivo2.sr_id(f["fixtureId"]), "t": f["startTime"],
                                 "n1": f["participant1Name"], "n2": f["participant2Name"]}
                                for f in r.json() if f.get("fixtureId") and f.get("startTime")]
            log("oddspapi fixtures: http", r.status_code, len(_fx["lista"]))
        except Exception as e:
            log("oddspapi fixtures:", type(e).__name__)  # nunca str(e): llevaria la URL con la clave
    if _fx["lista"]:
        return _fx["lista"]
    try:
        return json.load(open("oddspapi_hoy.json", encoding="utf-8")).get("fixtures") or []
    except Exception:
        return []

def busca(c, n1, n2, inicio_ms):
    """(match_id, sr, candidato) del partido de la pagina: por apellidos y hora de inicio."""
    a1, a2 = ape(n1), ape(n2)
    t = datetime.fromtimestamp(inicio_ms / 1000, timezone.utc) if inicio_ms else None
    mid = sr = None
    if t:
        lo = (t.timestamp() - 1800); hi = (t.timestamp() + 1800)
        for r in c.execute("""SELECT m.id, m.start_date, a.name x1, b.name x2 FROM matches m
                              JOIN players a ON a.id=m.p1_id JOIN players b ON b.id=m.p2_id
                              WHERE m.start_date BETWEEN ? AND ?""",
                           (datetime.fromtimestamp(lo, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"),
                            datetime.fromtimestamp(hi, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"))):
            x = vivo2.norm(r["x1"]) + "|" + vivo2.norm(r["x2"])
            if a1 and a2 and a1[:5] in x and a2[:5] in x:
                mid = r["id"]; break
    if mid:
        f = c.execute("SELECT sr_id FROM stake_ids WHERE match_id=?", (mid,)).fetchone()
        if f:
            sr = f["sr_id"]
    if not sr:
        for f in fixtures_oddspapi():
            x = vivo2.norm(f["n1"]) + "|" + vivo2.norm(f["n2"])
            if a1 and a2 and a1[:5] in x and a2[:5] in x and (
                    not t or abs(vivo2.ts(f["t"]).timestamp() - t.timestamp()) < 1800):
                sr = f["sr"]; break
    cand = bool(mid and c.execute("SELECT 1 FROM candidatos WHERE match_id=?", (mid,)).fetchone())
    return mid, sr, cand

def cdn(sr):
    """Como vivo2.estado, pero ademas con la hora del ultimo snapshot."""
    import httpx
    r = httpx.get(vivo2.BASE.format(sr, vivo2.token()),
                  headers={"User-Agent": vivo2.UA, "Accept": "application/json",
                           "Origin": "https://stake.com", "Referer": "https://stake.com/"}, timeout=20)
    if r.status_code != 200:
        return None
    for h in (r.json().get("data") or {}).get("market_probability_histories") or []:
        if h.get("market_id") != vivo2.MERCADO:
            continue
        sn = [s for s in (h.get("probability_snapshots") or []) if s.get("updated_at")]
        if not sn:
            return None
        u = max(sn, key=lambda s: s["updated_at"])
        pr = {o["outcome_id"]: o["probability"] for o in (u.get("outcome_probabilities") or [])}
        if "4" in pr and "5" in pr:
            return pr["4"], pr["5"], bool(u.get("is_available")), u["updated_at"]
    return None

def main():
    nuevo = not os.path.exists(CSV)
    f = open(CSV, "a", newline="", encoding="utf-8")
    w = csv.DictWriter(f, fieldnames=CAMPOS)
    if nuevo:
        w.writeheader(); f.flush()
    log("inicio; parada a las", PARA)
    filas = 0; ultimo_latido = 0
    with sync_playwright() as p:
        br = p.chromium.launch(channel="msedge", headless=False,
                               ignore_default_args=["--enable-automation"],
                               args=["--disable-blink-features=AutomationControlled",
                                     "--window-position=-32000,-32000", "--window-size=1280,900",
                                     "--no-first-run", "--no-default-browser-check"])
        ctx = br.new_context(locale="es-ES", viewport={"width": 1280, "height": 900})
        ctx.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
        pg = ctx.new_page()
        cargada = 0
        while time.strftime("%H:%M") != PARA:
            try:
                if time.time() - cargada > RECARGA:
                    pg.goto(LIGA, wait_until="domcontentloaded", timeout=60000)
                    pg.wait_for_timeout(12000)
                    cargada = time.time()
                bloques = pg.evaluate(LEE)
                pre = [b for b in bloques if not b["vivo"] and len(b["out"]) == 2]
                if pre:
                    c = sqlite3.connect("file:data.db?mode=ro", uri=True); c.row_factory = sqlite3.Row
                    for b in pre:
                        n1, n2 = b["out"][0]["n"], b["out"][1]["n"]
                        try:
                            q1, q2 = [float(o["q"].replace(",", ".")) for o in b["out"]]
                        except ValueError:
                            continue  # suspendido o sin cuota
                        m = re.search(r"/(\d{13})-", b["href"])
                        ms = int(m.group(1)) if m else None
                        mid, sr, cand = busca(c, n1, n2, ms)
                        e = cdn(sr) if sr else None
                        ahora = datetime.now(timezone.utc)
                        w.writerow({"hora_utc": ahora.strftime("%Y-%m-%dT%H:%M:%S"),
                                    "faltan_min": round((ms / 1000 - ahora.timestamp()) / 60, 2) if ms else "",
                                    "match_id": mid or "", "sr": sr or "", "n1": n1, "n2": n2,
                                    "cuota1": q1, "cuota2": q2,
                                    "p1": e[0] if e else "", "p2": e[1] if e else "",
                                    "cdn_disponible": e[2] if e else "", "cdn_actualizado": e[3] if e else "",
                                    "candidato": int(cand), "href": b["href"]})
                        filas += 1
                    c.close(); f.flush()
                if time.time() - ultimo_latido > 600:
                    log("vivo; bloques", len(bloques), "prepartido", len(pre), "filas", filas)
                    ultimo_latido = time.time()
            except Exception as e:
                log("error", type(e).__name__, str(e).splitlines()[0][:150] if str(e) else "")
                cargada = 0
                time.sleep(10)
            time.sleep(CADA)
        br.close()
    log("fin; filas", filas)

if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("caida", traceback.format_exc().splitlines()[-1])
