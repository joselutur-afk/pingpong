import json, re, sys, unicodedata, contextlib
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from db import conn

RUTA = sys.argv[1] if len(sys.argv) > 1 else "pagina.html"

def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z]", "", s.lower())

def palabras(s):
    return [w for w in re.findall(r"[A-Za-z]+", s or "") if len(w) >= 3]

def bloques(html):
    for m in re.finditer(r'<script type="application/json" data-sveltekit-fetched[^>]*>(.*?)</script>', html, re.S):
        try:
            env = json.loads(m.group(1))
            yield json.loads(env.get("body") or "{}")
        except Exception:
            continue

def urls(html):
    out = []
    for u, e, slug in re.findall(r'"url":"(https://stake\.com/[^"]*?/(\d{13})-([^"]+))"', html):
        out.append((slug, u))
    return out

def busca_url(um, nombre, dt):
    lados = [x.split(",")[0] for x in nombre.split(" - ")]
    if len(lados) != 2:
        return ""
    a, b = norm(lados[0]), norm(lados[1])
    if not a or not b:
        return ""
    ms = int(dt.timestamp() * 1000)
    for slug, u in um:
        t = norm(slug)
        if a not in t or b not in t:
            continue
        m = re.search(r"/(\d{13})-", u)
        if not m or abs(int(m.group(1)) - ms) > 60000:
            continue
        return u
    return ""

def fixtures(html):
    for j in bloques(html):
        sp = ((j.get("data") or {}).get("slugSport")) or {}
        for t in sp.get("firstTournament") or []:
            for f in t.get("fixtureList") or []:
                ext = f.get("extId") or ""
                if not ext.startswith("sr:match:"):
                    continue
                yield ext.split(":")[-1], f.get("name") or "", (f.get("data") or {}).get("startTime") or ""

def ts(s):
    s = (s or "").strip()
    if not s:
        raise ValueError("vacio")
    if not re.match(r"^\d{4}-\d{2}-\d{2}[T ]", s):
        return parsedate_to_datetime(s.replace("Z", " GMT")).astimezone(timezone.utc)
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)

def main():
    print("1 leyendo", RUTA, flush=True)
    html = open(RUTA, encoding="utf-8", errors="replace").read()
    print("   bytes:", len(html), flush=True)
    um = urls(html)
    fx = []
    for srid, nombre, hora in fixtures(html):
        try:
            t = ts(hora)
            fx.append((srid, nombre, t, busca_url(um, nombre, t)))
        except Exception as e:
            print("   fecha ilegible:", repr(hora), e, flush=True)
    print("2 fixtures con fecha valida:", len(fx), flush=True)
    if not fx:
        print("Sin fixtures utilizables. Vuelve a guardar pagina.html.")
        return
    ahora = datetime.now(timezone.utc)
    lo = (ahora - timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
    hi = (ahora + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M:%SZ")
    n = pares = 0
    with contextlib.closing(conn()) as c:
        print("3 creando tabla stake_ids", flush=True)
        c.execute("CREATE TABLE IF NOT EXISTS stake_ids(match_id INTEGER PRIMARY KEY, sr_id TEXT, visto TEXT, url TEXT)")
        c.commit()
        print("4 buscando partidos entre", lo, "y", hi, flush=True)
        filas = c.execute("SELECT id, p1_id, p2_id, start_date FROM matches WHERE start_date BETWEEN ? AND ?", (lo, hi)).fetchall()
        print("   partidos en ventana:", len(filas), flush=True)
        for m in filas:
            n1 = c.execute("SELECT name FROM players WHERE id=?", (m["p1_id"],)).fetchone()
            n2 = c.execute("SELECT name FROM players WHERE id=?", (m["p2_id"],)).fetchone()
            if not n1 or not n2:
                continue
            a1, a2 = palabras(n1["name"]), palabras(n2["name"])
            if not a1 or not a2:
                continue
            s1, s2 = norm(a1[0]), norm(a2[0])
            if not s1 or not s2:
                continue
            for srid, nombre, dt_fx, uurl in fx:
                q = norm(nombre)
                c1, c2 = s1 in q, s2 in q
                if not (c1 or c2):
                    continue
                pares += 1
                dt = abs((dt_fx - ts(m["start_date"])).total_seconds())
                if (c1 and c2 and dt > 900) or (not (c1 and c2) and dt > 180):
                    continue
                c.execute("INSERT INTO stake_ids(match_id, sr_id, visto, url) VALUES(?,?,?,?) ON CONFLICT(match_id) DO UPDATE SET sr_id=excluded.sr_id, visto=excluded.visto, url=excluded.url", (m["id"], srid, ahora.isoformat(), uurl))
                print("   emparejado", m["id"], s1, s2, "-> sr:match:" + srid, int(dt), "s", flush=True)
                n += 1
                break
        c.commit()
        tot = c.execute("SELECT COUNT(*) FROM stake_ids").fetchone()[0]
    print("5 candidatos por nombre:", pares, " emparejados:", n, " total stake_ids:", tot, flush=True)

if __name__ == "__main__":
    main()


