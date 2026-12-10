import time
from datetime import timedelta

API = "https://api.league-pro.com/matches"
H = {"User-Agent": "Mozilla/5.0"}
PAG = 100  # maximo que admite la API (con mas responde 422)

def partidos_dia(cl, d, pasadas=4):
    """Todos los partidos de un dia, sin repetidos ni huecos.
    La API no tiene orden estable entre paginas: en una pasada salen partidos repetidos
    y faltan otros. Se repite la pasada completa, juntando por id, hasta tener total_items."""
    vistos, total = {}, 0
    for n in range(1, pasadas + 1):
        offset = 0
        while True:
            r = cl.get(API, params={"date_from": d.isoformat(),
                                    "date_to": (d + timedelta(days=1)).isoformat(),
                                    "limit": PAG, "offset": offset}, headers=H, timeout=30)
            r.raise_for_status()
            j = r.json(); items = j.get("items", [])
            total = j["pagination"]["total_items"]
            for m in items:
                vistos[m["id"]] = m
            offset += PAG
            if not items or offset >= total:
                break
            time.sleep(0.3)
        if len(vistos) >= total:
            break
    if len(vistos) < total:
        print(f"aviso {d}: {len(vistos)} de {total} partidos tras {pasadas} pasadas")
    return list(vistos.values())
