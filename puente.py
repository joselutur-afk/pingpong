import hmac, subprocess, urllib.parse
from http.server import BaseHTTPRequestHandler as B, ThreadingHTTPServer as S

TOK = open("puente.tok").read().strip()
RAIZ = r"C:\pingpong"

class H(B):
    def do_GET(s):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(s.path).query)
        # El token va en la cabecera X-Token, no en la URL (?tok=), para que no
        # quede guardado en historiales ni registros. ?tok= ya no se acepta.
        if not hmac.compare_digest(s.headers.get("X-Token", "").encode(), TOK.encode()):
            s.send_response(403); s.end_headers(); s.wfile.write(b"token"); return
        if urllib.parse.urlparse(s.path).path == "/ping":
            s.send_response(200); s.end_headers(); s.wfile.write(b"ok"); return
        c = q.get("cmd", [""])[0]
        if not c:
            s.send_response(400); s.end_headers(); s.wfile.write(b"sin cmd"); return
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command", c], cwd=RAIZ,
                               capture_output=True, text=True, timeout=180)
            o = (r.stdout or "") + (("\n[stderr]\n" + r.stderr) if r.stderr else "")
        except subprocess.TimeoutExpired:
            o = "timeout"
        b = o[:20000].encode("utf-8", "replace")
        s.send_response(200); s.send_header("Content-Length", str(len(b))); s.end_headers(); s.wfile.write(b)
    def log_message(s, *a):
        pass

S(("127.0.0.1", 8765), H).serve_forever()
