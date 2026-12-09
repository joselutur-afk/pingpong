import os, subprocess

def perfiles():
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force"], timeout=60)
    except Exception:
        pass
    for f in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        try:
            os.remove(os.path.join("edgeprofile", f))
        except Exception:
            pass
