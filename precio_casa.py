"""Cuota real de una casa con licencia en Espana (DGOJ) para un partido, via oddspapi.

Solo se usa para registrar la cuota junto a la senal: no interviene en ninguna decision.
Nunca lanza excepciones: si algo falla devuelve None y la senal sigue su curso."""
import os, threading, time
from datetime import datetime, timezone

# Apagado el 15/12: el plan gratuito de oddspapi (250 peticiones) esta agotado y cada llamada
# devuelve 429. Con ACTIVA = False no se hace ninguna llamada y las columnas quedan a NULL.
ACTIVA = False
URL = "https://api.oddspapi.io/v4/odds"
CASAS = ("bwin.es", "paf.es")  # por orden de prioridad
TIMEOUT = 10
PAUSA = 5.5  # oddspapi responde 429 con menos de ~5,2 s entre llamadas
_ultima = [0.0]
_cerrojo = threading.Lock()

def fixture_de_sr(sr):
    """fixtureId de oddspapi a partir del sr:match: inverso de vivo2.sr_id (25 = tenis de mesa,
    036349 = Czech Liga Pro). Comprobado con /v4/fixtures y /v4/odds del 15/12."""
    return f"id25036349{sr}" if sr else None

def _lee(o):
    p = o["players"]["0"]
    if p.get("active") is False or not p.get("price"):
        return None, None
    return float(p["price"]), p.get("changedAt")

def precio_casa(fixture_id):
    """-> {casa, precio_lado0, precio_lado1, cambiado_en, edad_min} o None."""
    return _consulta(fixture_id)[0]

def _consulta(fixture_id):
    """-> (dict de precio_casa() o None, codigo http). http = 0 si fallo la red o hubo
    otra excepcion, None si no habia fixture_id que consultar.
    Lado 0/1 = participante 1/2 de oddspapi, el mismo orden que el sr:match y que matches
    (146 de 146 partidos con el mismo orden el 15/12). cambiado_en = el changedAt mas reciente
    de las dos cuotas."""
    if not fixture_id:
        return None, None
    http = 0
    try:
        import httpx
        with _cerrojo:
            espera = PAUSA - (time.time() - _ultima[0])
            if espera > 0:
                time.sleep(espera)
            try:
                r = httpx.get(URL, params={"fixtureId": fixture_id, "apiKey": os.getenv("ODDSPAPI_KEY") or ""},
                              timeout=TIMEOUT)
            finally:
                _ultima[0] = time.time()
        http = r.status_code
        if http != 200:
            print("precio_casa: http", http, flush=True)
            return None, http
        casas = r.json().get("bookmakerOdds") or {}
        for casa in CASAS:
            b = casas.get(casa)
            if not b or b.get("suspended") or b.get("bookmakerIsActive") is False:
                continue
            try:
                oc = b["markets"]["251"]["outcomes"]
                q0, t0 = _lee(oc["251"]); q1, t1 = _lee(oc["252"])
            except Exception:
                continue
            if not q0 or not q1:
                continue
            cambiado = max(t for t in (t0, t1) if t) if (t0 or t1) else None
            edad = None
            if cambiado:
                edad = (datetime.now(timezone.utc) -
                        datetime.fromisoformat(cambiado.replace("Z", "+00:00"))).total_seconds() / 60
            return {"casa": casa, "precio_lado0": q0, "precio_lado1": q1,
                    "cambiado_en": cambiado, "edad_min": edad}, http
        return None, http  # 200 pero sin bwin.es ni paf.es con las dos cuotas
    except Exception as e:
        print("precio_casa:", type(e).__name__, flush=True)  # nunca str(e): podria llevar la URL con la clave
        return None, http

def columnas(fixture_id, side, p_model):
    """(price_casa, casa, cuota_cambiada_en, edad_cuota_min, edge_real, http); los cinco primeros
    None si no hay cuota. http: codigo de oddspapi, 0 si fallo la red, None si no habia fixture."""
    if not ACTIVA:
        return (None,) * 6
    d, http = _consulta(fixture_id)
    if not d:
        return (None,) * 5 + (http,)
    q = d["precio_lado0"] if side == 0 else d["precio_lado1"]
    return q, d["casa"], d["cambiado_en"], d["edad_min"], p_model * q - 1, http
