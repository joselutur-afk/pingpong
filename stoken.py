import re, urllib.parse

def leer_token(ruta="stake.tok"):
    """Devuelve solo el valor de T= de stake.tok.

    Acepta: el valor tal cual (como lo guarda fetch.py), la URL completa de
    market-probability-history, o el valor sin decodificar (%7E en vez de ~).
    Tolera BOM, espacios/saltos de linea y comillas alrededor.
    """
    t = open(ruta, encoding="utf-8-sig").read().strip().strip("\"'")
    m = re.search(r"[?&]T=([^&\s]+)", t)
    if m:                                   # URL entera: sacar T= y decodificar, igual que fetch.py
        return urllib.parse.unquote(m.group(1))
    if "~" not in t and "%7e" in t.lower():  # valor pegado sin decodificar
        return urllib.parse.unquote(t)
    return t                                # ya decodificado: no tocar (evita doble decodificacion)
