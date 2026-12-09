import re, urllib.parse
import ids
from playwright.sync_api import sync_playwright

html = open("pagina2.html", encoding="utf-8").read()
srid, nombre, _ = list(ids.fixtures(html))[0]
apellido = nombre.split(",")[0].strip()
print("objetivo", srid, apellido)
tok = {}

def on_req(req):
    if "market-probability-history" in req.url and "T=" in req.url:
        t = urllib.parse.unquote(re.search(r"[?&]T=([^&]+)", req.url).group(1))
        if len(t) >= 150:
            tok["t"] = t

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context("edgeprofile", channel="msedge", headless=False,
        ignore_default_args=["--enable-automation"],
        args=["--disable-blink-features=AutomationControlled", "--window-position=-32000,-32000", "--window-size=1280,900"],
        locale="es-ES", viewport={"width": 1280, "height": 900})
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    pg.on("request", on_req)
    pg.goto("https://stake.com/es/sports/table-tennis", wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_function("document.title.includes('Tenis')", timeout=60000)
    try:
        pg.get_by_text(apellido, exact=False).first.click(timeout=20000)
        pg.wait_for_timeout(15000)
        print("url", pg.url[:120])
    except Exception as e:
        print("fallo clic", type(e).__name__)
    print("tok", len(tok.get("t", "")))
    ctx.close()
