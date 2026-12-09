import os, re, sys, time, urllib.parse
from playwright.sync_api import sync_playwright
from stoken import leer_token

URL = "https://stake.com/es/sports/table-tennis"
PERFIL = os.path.abspath("edgeprofile")
SALIDA = sys.argv[1] if len(sys.argv) > 1 else "pagina.html"
INTENTOS = 3
tok = {}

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
        print("sin url de partido", flush=True)
        return
    u = m.group(1)
    for i in range(1, 4):
        try:
            pg.goto(u, wait_until="domcontentloaded", timeout=60000)
            pg.wait_for_timeout(15000)
        except Exception as e:
            print("fallo captura", i, type(e).__name__, flush=True)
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
                print("http", st, "bytes", len(html.encode("utf-8")), "sr:match", html.count("sr:match"), "intento", i, flush=True)
                break
            except Exception as e:
                print("fallo intento", i, type(e).__name__, flush=True)
                if i < INTENTOS:
                    time.sleep(5)
                else:
                    print("sin pagina valida, se conserva la anterior", flush=True)
        if not token_vigente():
            print("token caducando, capturando", flush=True)
            captura_token(pg, html)
        t = tok.get("t", "")
        if len(t) >= 150:
            open("stake.tok", "w").write(t)
            print("token renovado", len(t), flush=True)
        elif not token_vigente():
            print("sin token capturado", flush=True)
        else:
            print("token vigente, sin captura", flush=True)
        ctx.close()

if __name__ == "__main__":
    main()

