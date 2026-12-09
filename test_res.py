import time
from playwright.sync_api import sync_playwright

CAND = ["https://stake.com/es/sports/table-tennis/results",
        "https://stake.com/es/sports/table-tennis?tab=results"]

def abrir(p):
    for i in range(1, 5):
        try:
            return p.chromium.launch_persistent_context("edgeprofile", channel="msedge", headless=False,
                ignore_default_args=["--enable-automation"],
                args=["--disable-blink-features=AutomationControlled", "--window-position=-32000,-32000", "--window-size=1280,900"],
                locale="es-ES", viewport={"width": 1280, "height": 900})
        except Exception as e:
            print("reintento apertura", i, type(e).__name__, flush=True)
            time.sleep(5)
    raise SystemExit("no abre")

with sync_playwright() as p:
    ctx = abrir(p)
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    for u in CAND:
        try:
            r = pg.goto(u, wait_until="domcontentloaded", timeout=45000)
            pg.wait_for_timeout(8000)
            h = pg.content()
            print(u.rsplit("/", 1)[-1], "->", r.status, "|", pg.title()[:50], "| sr:match en DOM", h.count("sr:match"))
        except Exception as e:
            print(u, "fallo", type(e).__name__)
    ctx.close()
