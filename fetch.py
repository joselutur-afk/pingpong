import os, re, sys, time, urllib.parse
from playwright.sync_api import sync_playwright
from stoken import leer_token

URL = "https://stake.com/es/sports/table-tennis"
PERFIL = os.path.abspath("edgeprofile")
SALIDA = sys.argv[1] if len(sys.argv) > 1 else "pagina.html"
INTENTOS = 3
tok = {}

def log(*a):
    # Cada linea de fetch.log con fecha y hora: permite ver cuando se renueva el token
    print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)

def motivo(e):
    # Primera linea del mensaje de Playwright (sin el "Call log"); solo URLs de paginas, nunca el token
    return "| " + (str(e).strip().splitlines() or [""])[0][:150]

def caduca(t):
    m = re.search(r"(?:^|~)exp=(\d+)", t)
    return time.strftime("%d/%m %H:%M", time.localtime(int(m.group(1)))) if m else "?"

def guarda_token(t, ruta="stake.tok"):
    """Guarda el token solo si su exp es posterior a ahora, y de forma atomica: se escribe
    un temporal y se renombra encima, asi stake.tok nunca queda a medias."""
    m = re.search(r"(?:^|~)exp=(\d+)", t)
    if not m:
        log("token descartado: sin campo exp")
        return False
    if int(m.group(1)) <= time.time():
        log("token descartado: ya caducado, exp", caduca(t))
        return False
    tmp = os.path.splitext(ruta)[0] + ".nuevo.tok"  # *.tok esta en .gitignore
    try:
        with open(tmp, "w") as f:
            f.write(t)
            f.flush()
            os.fsync(f.fileno())
        for i in range(5):
            try:
                os.replace(tmp, ruta)  # en el mismo disco el cambio es de golpe
                return True
            except PermissionError:  # Windows: otro proceso leyendo stake.tok justo ahora
                if i == 4:
                    raise
                time.sleep(0.2)
    except Exception as e:
        log("fallo al guardar el token, se conserva el anterior:", type(e).__name__)
        try:
            os.remove(tmp)
        except OSError:
            pass
    return False

def on_req(req):
    u = req.url
    if "market-probability-history" in u and "T=" in u:
        m = re.search(r"[?&]T=([^&]+)", u)
        if m:
            t = urllib.parse.unquote(m.group(1))
            if len(t) >= 150:
                tok["t"] = t

def token_vigente():
    try:
        exp = int(re.search(r"(?:^|~)exp=(\d+)", leer_token()).group(1))
        return exp - time.time() > 6 * 3600
    except Exception:
        return False

def intento(pg):
    pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_function("document.title.includes('Tenis')", timeout=60000)
    resp = pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
    html = resp.text()
    if html.count("sr:match") == 0:
        raise RuntimeError("sin sr:match")
    return resp.status, html

def captura_token(pg, html):
    m = re.search(r'"url":"(https://stake\.com/es/sports/table-tennis/[^"]+)"', html)
    if not m:
        log("sin url de partido")
        return
    u = m.group(1)
    for i in range(1, 4):
        try:
            pg.goto(u, wait_until="domcontentloaded", timeout=60000)
            pg.wait_for_timeout(15000)
        except Exception as e:
            log("fallo captura", i, type(e).__name__, motivo(e))
        if tok.get("t"):
            return
        time.sleep(4)

def main():
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            PERFIL, channel="msedge", headless=False,
            ignore_default_args=["--enable-automation"],
            args=["--disable-blink-features=AutomationControlled",
                  "--window-position=-32000,-32000", "--window-size=1280,900",
                  "--no-first-run", "--no-default-browser-check"],
            locale="es-ES", viewport={"width": 1280, "height": 900})
        ctx.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        pg.on("request", on_req)
        html = ""
        for i in range(1, INTENTOS + 1):
            try:
                st, html = intento(pg)
                open(SALIDA, "w", encoding="utf-8").write(html)
                log("http", st, "bytes", len(html.encode("utf-8")), "sr:match", html.count("sr:match"), "intento", i)
                break
            except Exception as e:
                log("fallo intento", i, type(e).__name__, motivo(e))
                if i < INTENTOS:
                    time.sleep(5)
                else:
                    log("sin pagina valida, se conserva la anterior")
        if not token_vigente():
            log("token caducando, capturando")
            captura_token(pg, html)
        t = tok.get("t", "")
        if len(t) >= 150 and guarda_token(t):
            log("token renovado", len(t), "caduca", caduca(t))
        elif not token_vigente():
            log("sin token capturado")
        else:
            log("token vigente, sin captura")
        ctx.close()

if __name__ == "__main__":
    main()

