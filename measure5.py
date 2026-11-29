import os, sys, time, json, pickle, unicodedata, re, httpx
from datetime import datetime, timedelta as _td
from dotenv import load_dotenv
load_dotenv(".env")
from db import conn
from model import feats, BASE, K

KEY = os.getenv("ODDSPAPI_KEY"); B = "https://api.oddspapi.io/v4"
CACHE = "med.json"; MIN_ODDS = 1.50
OFFS = (1.0, 0.5)
PB = [(0.52,0.55),(0.55,0.58),(0.58,0.62),(0.62,0.66),(0.66,0.72),(0.72,0.81)]
OB = [(1.50,1.60),(1.60,1.70),(1.70,1.85),(1.85,2.10),(2.10,2.60),(2.60,99)]

def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"[^a-z]", "", s.lower())

def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))

def fetch(dia, cache, c, sc, lr, ratings):
    dia2 = (datetime.fromisoformat(dia) + _td(days=1)).date().isoformat()
    r = httpx.get(f"{B}/fixtures", params={"tournamentId":"36349","from":dia,"to":dia2,"apiKey":KEY}, timeout=40)
    print("HTTP", r.status_code, dia)
    print({k:v for k,v in r.headers.items() if any(t in k.lower() for t in ("rate","quota","limit"))})
    if r.status_code == 429:
        print("429 en fixtures"); return False
    if r.status_code != 200:
        print(r.text[:150]); return True
    fx = r.json(); print("fixtures", len(fx)); time.sleep(2)
    out = []
    for f in fx:
        n1f = norm(f.get("participant1ShortName") or f.get("participant1Name") or "")
        n2f = norm(f.get("participant2ShortName") or f.get("participant2Name") or "")
        if not n1f or not n2f: continue
        start = ts(f["startTime"])
        lo = (start - _td(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
        hi = (start + _td(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
        cand = c.execute("""SELECT m.id, a.name n1, b.name n2 FROM matches m
                            JOIN players a ON a.id=m.p1_id JOIN players b ON b.id=m.p2_id
                            WHERE m.start_date BETWEEN ? AND ? AND m.score1 IS NOT NULL""", (lo,hi)).fetchall()
        row = None
        for x in cand:
            s1, s2 = norm(x["n1"].split()[0]), norm(x["n2"].split()[0])
            if len(s1) < 3 or len(s2) < 3: continue
            if (s1 in n1f and s2 in n2f) or (s2 in n1f and s1 in n2f):
                row = x; break
        if not row: continue
        time.sleep(5.2)
        h = httpx.get(f"{B}/historical-odds", params={"fixtureId":f["fixtureId"],"bookmakers":"stake","apiKey":KEY}, timeout=40)
        if h.status_code == 429:
            print("429 en odds, paro"); cache[dia] = out; json.dump(cache, open(CACHE,"w")); return False
        if h.status_code != 200: continue
        try:
            mk = h.json()["bookmakers"]["stake"]["markets"]["251"]["outcomes"]
            a1 = [[s["createdAt"], s["price"]] for s in mk["251"]["players"]["0"] if s.get("createdAt") and s.get("active") is not False]
            a2 = [[s["createdAt"], s["price"]] for s in mk["252"]["players"]["0"] if s.get("createdAt") and s.get("active") is not False]
            if not a1 or not a2: continue
        except (KeyError, TypeError): continue
        m = c.execute("SELECT * FROM matches WHERE id=?", (row["id"],)).fetchone()
        e1 = ratings.get(m["p1_id"], BASE); e2 = ratings.get(m["p2_id"], BASE)
        p = float(lr.predict_proba(sc.transform([feats(c, m, e1, e2)]))[0][1])
        win = 1 if m["score1"] > m["score2"] else 0
        out.append({"start":start.isoformat(),"p1":p,"p2":1-p,"a1":a1,"a2":a2,"win":win})
        exp = 1/(1+10**((e2-e1)/400))
        ratings[m["p1_id"]] = e1 + K*(win-exp)
        ratings[m["p2_id"]] = e2 + K*((1-win)-(1-exp))
    cache[dia] = out; json.dump(cache, open(CACHE,"w"))
    print("guardados", len(out), dia)
    return True

def precio(a, corte):
    b = [x for x in a if ts(x[0]) < corte]
    return max(b, key=lambda x: x[0])[1] if b else None

def bloque(recs, off):
    fila = []
    for r in recs:
        corte = ts(r["start"]) - _td(hours=off)
        o1, o2 = precio(r["a1"], corte), precio(r["a2"], corte)
        if o1 is None or o2 is None: continue
        fila.append((r["p1"], r["p2"], o1, o2, r["win"]))
    print(f"\n=== a {off} h: {len(fila)} partidos")
    def roi(sel):
        n=0; b=0.0
        for p1,p2,o1,o2,win in fila:
            for p,o in ((p1,o1),(p2,o2)):
                if o < MIN_ODDS or not sel(p,o): continue
                n+=1; b += (o-1) if ((p==p1 and win==1) or (p==p2 and win==0)) else -1
        return n, (b/n*100 if n else 0.0)
    print(" por probabilidad")
    for a,b in PB:
        n,r_ = roi(lambda p,o,a=a,b=b: a <= p < b)
        print(f"  {a:.2f}-{b:.2f}  n={n:4d}  ROI={r_:+6.1f}%")
    print(" por cuota")
    for a,b in OB:
        n,r_ = roi(lambda p,o,a=a,b=b: a <= o < b)
        print(f"  {a:.2f}-{b:.2f}  n={n:4d}  ROI={r_:+6.1f}%")
    print(" por prob y cuota")
    for a,b in PB:
        for x,y in OB:
            n,r_ = roi(lambda p,o,a=a,b=b,x=x,y=y: a <= p < b and x <= o < y)
            if n: print(f"  p{a:.2f}-{b:.2f} o{x:.2f}-{y:.2f}  n={n:4d}  ROI={r_:+6.1f}%")

def main():
    dias = sys.argv[1:]
    if not dias: raise SystemExit("uso: python3 measure5.py 2026-09-16 [mas dias]")
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    sc, lr, ratings = pickle.load(open("bt.pkl","rb"))
    c = conn()
    for d in dias:
        if d in cache:
            print("cache", d, len(cache[d])); continue
        if not fetch(d, cache, c, sc, lr, ratings): break
    recs = [x for d in dias for x in cache.get(d, [])]
    print("\ntotal partidos:", len(recs))
    for off in OFFS: bloque(recs, off)

main()
