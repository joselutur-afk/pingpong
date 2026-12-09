import hmac, subprocess, urllib.parse
from http.server import BaseHTTPRequestHandler as B, ThreadingHTTPServer as S

TOK = open("puente.tok").read().strip()
RAIZ = r"C:\pingpong"

MAX_CMD = 64 * 1024  # bytes del cuerpo del POST

class H(B):
    def responde(s, codigo, b):
        s.send_response(codigo); s.send_header("Content-Length", str(len(b))); s.end_headers(); s.wfile.write(b)
    def autorizado(s):
        # El token va en la cabecera X-Token, no en la URL (?tok=), para que no
        # quede guardado en historiales ni registros. ?tok= ya no se acepta.
        return hmac.compare_digest(s.headers.get("X-Token", "").encode(), TOK.encode())
    def do_GET(s):
        if not s.autorizado():
            return s.responde(403, b"token")
        if urllib.parse.urlparse(s.path).path == "/ping":
            return s.responde(200, b"ok")
        # Los comandos ya no van en la URL (?cmd=): se mandan por POST.
        return s.responde(405, b"usa POST con el comando en el cuerpo")
    def do_POST(s):
        if not s.autorizado():
            return s.responde(403, b"token")
        try:
            n = int(s.headers.get("Content-Length", "0"))
        except ValueError:
            return s.responde(400, b"Content-Length invalido")
        if n > MAX_CMD:
            return s.responde(413, b"comando demasiado largo")
        c = s.rfile.read(n).decode("utf-8", "replace").strip() if n > 0 else ""
        if not c:
            return s.responde(400, b"sin cmd")
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command", c], cwd=RAIZ,
                               capture_output=True, text=True, timeout=180)
            o = (r.stdout or "") + (("\n[stderr]\n" + r.stderr) if r.stderr else "")
        except subprocess.TimeoutExpired:
            o = "timeout"
        s.responde(200, o[:20000].encode("utf-8", "replace"))
    def log_message(s, *a):
        pass

S(("127.0.0.1", 8765), H).serve_forever()
