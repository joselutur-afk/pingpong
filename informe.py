import os, re, sys, httpx
from datetime import datetime, timedelta, timezone
from db import conn
from margen import cuota_est

# Uso: python informe.py            -> imprime y envia a Telegram
#      python informe.py --prueba   -> solo imprime (para revisar sin enviar)
# El bot importa genera() para el informe de 24 h bajo demanda (boton "Informe 24h" y /informe).

def env(k, defecto=None):
    if os.environ.get(k):  # el entorno manda sobre .env (util para pruebas)
        return os.environ[k]
    try:
        for line in open(".env", encoding="utf-8"):
            if line.startswith(k + "="):
                return line.strip().split("=", 1)[1]
    except Exception:
        pass
    return defecto

def cred():
    tok = chat = None
    for line in open(".env"):
        if "=" not in line or line.strip().startswith("#"): continue
        k, v = line.strip().split("=", 1)
        if re.fullmatch(r"\d+:[A-Za-z0-9_-]{30,}", v): tok = v
        elif re.fullmatch(r"-?\d{8,12}", v) and "CHAT" in k.upper(): chat = v
    return tok, chat

# Stake de referencia y punto de corte, en .env. Para resetear el informe basta con cambiar
# INFORME_DESDE (fecha ISO con zona, p. ej. 2026-12-09T21:00+01:00). Los datos no se borran.
STAKE = float(env("INFORME_STAKE", "100"))
DESDE = datetime.fromisoformat(env("INFORME_DESDE", "2000-01-01T00:00+00:00"))
if DESDE.tzinfo is None:
    DESDE = DESDE.astimezone()  # sin zona: hora local del PC
AVISO = "<i>Cuotas estimadas: 1/mp de la CDN corregida por el margen de Stake (~12 %), no la cuota real medida.</i>"
MAX_TG = 4000  # Telegram corta en 4096 caracteres

loc = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone()
utc = lambda d: d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
h = lambda d: d.astimezone().strftime("%d/%m %H:%M")

def filas(c, desde_utc):
    # Una fila por partido, lado y tipo (0 prepartido, 1 en vivo): la primera senal de cada uno.
    # price_mercado es 1/mp de la CDN, sin margen; el ROI usa cuota_est (ver cuota()).
    # Si la columna aun no existe (bot sin reiniciar tras la migracion), se estima al vuelo.
    ce = "s.cuota_est" if any(r[1] == "cuota_est" for r in c.execute("PRAGMA table_info(signals)")) else "NULL"
    return c.execute(f"""SELECT s.tipo, s.side, s.price_mercado pm, s.price, s.edge, s.created_at, {ce} ce,
                               m.score1 s1, m.score2 s2, m.start_date, a.name n1, b.name n2
                        FROM signals s JOIN matches m ON m.id = s.match_id
                        JOIN players a ON a.id = m.p1_id JOIN players b ON b.id = m.p2_id
                        WHERE s.id IN (SELECT MIN(id) FROM signals WHERE created_at >= ?
                                       GROUP BY match_id, side, tipo)
                        ORDER BY m.start_date, s.tipo""", (desde_utc,)).fetchall()

def gano(r):
    return (r["side"] == 0 and r["s1"] > r["s2"]) or (r["side"] == 1 and r["s2"] > r["s1"])

def cuota(r):
    # Cuota real estimada: la guardada al crear la senal o, en las antiguas, 1/mp corregida
    # por el margen de Stake (margen.py). No es la cuota medida en Stake.
    if "ce" in r.keys() and r["ce"]:
        return r["ce"]
    return cuota_est(1 / (r["pm"] or r["price"]))

def cuenta(f):
    g = p = pend = 0; eur = 0.0
    for r in f:
        if r["s1"] is None: pend += 1; continue
        if gano(r): g += 1; eur += STAKE * (cuota(r) - 1)
        else: p += 1; eur -= STAKE
    roi = eur / ((g + p) * STAKE) * 100 if g + p else 0.0
    return g, p, pend, eur, roi

def tabla(f):
    out = ["            G-P  pend     EUR     ROI"]
    for nombre, sub in (("Prepartido", [r for r in f if r["tipo"] == 0]),
                        ("En vivo", [r for r in f if r["tipo"] == 1]),
                        ("Total", f)):
        g, p, pend, eur, roi = cuenta(sub)
        if nombre == "Total":
            out.append("-" * 37)
        gp = f"{g}-{p}"
        out.append(f"{nombre:<10} {gp:>5} {pend:>5} {eur:>+7.0f} {roi:>+6.1f}%" if g + p else
                   f"{nombre:<10} {gp:>5} {pend:>5} {'-':>7} {'-':>7}")
    return "\n".join(out)

def corto(nombre):
    # "Bilek Z" -> "Bilek Z"; recorta apellidos largos para que la linea quepa en el movil
    return nombre[:14]

def detalle(f):
    det = []
    for r in f:
        pick = corto(r["n1"] if r["side"] == 0 else r["n2"])
        tipo = "PRE " if r["tipo"] == 0 else "VIVO"
        hora = loc(r["start_date"]).strftime("%H:%M")
        if r["s1"] is None:
            det.append(f"{hora} {tipo} .. {pick:<14} {'':>3} {'pend.':>5}  @{cuota(r):.2f}")
            continue
        eur = STAKE * (cuota(r) - 1) if gano(r) else -STAKE
        det.append(f"{hora} {tipo} {'OK' if gano(r) else 'X '} {pick:<14} {r['s1']}-{r['s2']} {eur:>+5.0f}  @{cuota(r):.2f}")
    return det

def genera(movil=False, ahora=None):
    """Texto HTML del informe.
    movil=False: informe diario (ultimas 24 h acotadas por INFORME_DESDE + acumulado).
    movil=True:  bajo demanda, ventana movil de 24 h desde ahora, sin INFORME_DESDE ni acumulado."""
    ahora = ahora or datetime.now(timezone.utc)
    c = conn()
    try:
        if movil:
            inicio24 = ahora - timedelta(hours=24)
            f24 = filas(c, utc(inicio24))
            cab = (f"<b>INFORME 24 H {h(ahora)}</b>\n"
                   f"Stake {STAKE:.0f} EUR  ·  bajo demanda, desde {h(inicio24)}\n{AVISO}\n\n"
                   f"<pre>{tabla(f24)}</pre>")
        else:
            inicio24 = max(DESDE, ahora - timedelta(hours=24))
            f24, fall = filas(c, utc(inicio24)), filas(c, utc(DESDE))
            cab = (f"<b>INFORME {h(ahora)}</b>\n"
                   f"Stake {STAKE:.0f} EUR  ·  contando desde {h(DESDE)}\n{AVISO}\n\n"
                   f"<b>Ultimas 24 h</b> (desde {h(inicio24)})\n<pre>{tabla(f24)}</pre>\n"
                   f"<b>Acumulado</b> (desde {h(DESDE)})\n<pre>{tabla(fall)}</pre>")
    finally:
        c.close()
    det = detalle(f24)
    if movil and not det:
        return cab + "\nSin señales en las últimas 24 h."
    omit = 0
    while det:
        txt = cab + "\n<b>Detalle 24 h</b>\n<pre>" + "\n".join(det) + "</pre>"
        if omit:
            txt += f"\n({omit} lineas mas antiguas omitidas)"
        if len(txt) <= MAX_TG:
            return txt
        det.pop(0); omit += 1  # si no cabe en un mensaje, quita las mas antiguas
    return cab

def real(desde=None):
    """Senales con cuota real de casa espanola (price_casa) frente a 1/mp (price_mercado).
    Primera senal de cada partido, lado y tipo, como el informe. El % con price_casa se cuenta
    desde `desde` o, si no se da, desde la primera senal que la tiene."""
    c = conn()
    try:
        if not any(r[1] == "casa_http" for r in c.execute("PRAGMA table_info(signals)")):
            return "Sin columnas price_casa/casa_http todavia (falta la migracion de db.init())."
        if not desde:
            desde = c.execute("SELECT MIN(created_at) FROM signals WHERE price_casa IS NOT NULL").fetchone()[0]
        if not desde:
            return "Ninguna senal tiene price_casa todavia."
        f = c.execute("""SELECT s.tipo, s.side, s.price_mercado pm, s.price_casa pc, s.casa, s.edge, s.edge_real,
                                s.edad_cuota_min edad, s.casa_http http, m.score1 s1, m.score2 s2
                         FROM signals s JOIN matches m ON m.id = s.match_id
                         WHERE s.id IN (SELECT MIN(id) FROM signals WHERE created_at >= ?
                                        GROUP BY match_id, side, tipo)""", (desde,)).fetchall()
    finally:
        c.close()
    con = [r for r in f if r["pc"]]
    fin = [r for r in con if r["s1"] is not None]
    out = [f"COMPARACION CUOTA REAL (casa espanola) vs 1/mp - desde {h(loc(desde))}",
           f"senales {len(f)}  con price_casa {len(con)} ({len(con)/len(f)*100:.0f}%)  terminadas {len(fin)}"]
    for nombre, sub in (("Prepartido", [r for r in fin if r["tipo"] == 0]),
                        ("En vivo", [r for r in fin if r["tipo"] == 1]), ("Total", fin)):
        if not sub:
            out.append(f"{nombre:<10}  n 0"); continue
        g = sum(1 for r in sub if gano(r))
        roi = lambda q: sum((q(r) - 1) if gano(r) else -1 for r in sub) / len(sub) * 100
        out.append(f"{nombre:<10}  n {len(sub)}  aciertos {g}  ROI price_mercado {roi(lambda r: r['pm']):+.1f}%  "
                   f"ROI price_casa {roi(lambda r: r['pc']):+.1f}%  edge justo medio {sum(r['edge'] for r in sub)/len(sub)*100:+.1f}%  "
                   f"edge real medio {sum(r['edge_real'] for r in sub)/len(sub)*100:+.1f}%")
    if con:
        casas = {}
        for r in con:
            casas[r["casa"]] = casas.get(r["casa"], 0) + 1
        edades = sorted(r["edad"] for r in con if r["edad"] is not None)
        out.append("casas: " + ", ".join(f"{k} {v}" for k, v in casas.items()) +
                   (f"  edad cuota mediana {edades[len(edades)//2]:.0f} min" if edades else ""))
    sin = {}
    for r in f:
        if not r["pc"]:
            k = "sin dato" if r["http"] is None else str(r["http"])
            sin[k] = sin.get(k, 0) + 1
    out.append("sin price_casa por http: " + (", ".join(f"{k} {v}" for k, v in sorted(sin.items())) or "ninguna"))
    return "\n".join(out)

if __name__ == "__main__":
    if "--real" in sys.argv:
        i = sys.argv.index("--real")
        print(real(sys.argv[i + 1] if len(sys.argv) > i + 1 else None))
        raise SystemExit
    txt = genera()
    print(txt)

    if "--prueba" in sys.argv:
        print("\n(prueba: no se envia)")
        raise SystemExit
    tok, chat = cred()
    if tok and chat:
        try:
            httpx.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                       json={"chat_id": chat, "text": txt, "parse_mode": "HTML"}, timeout=30)
            print("\nenviado")
        except Exception as e:
            print("\nfallo envio:", type(e).__name__)
    else:
        print("\nsin credenciales, solo consola")
