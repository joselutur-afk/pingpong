import re, httpx
tok = chat = None
for l in open(".env"):
    if "=" not in l or l.strip().startswith("#"): continue
    k, v = l.strip().split("=", 1)
    if re.fullmatch(r"\d+:[A-Za-z0-9_-]{30,}", v): tok = v
    elif re.fullmatch(r"-?\d{8,12}", v) and "CHAT" in k.upper(): chat = v
txt = "TOKEN CADUCADO. Renueva stake.tok: abre un partido en Stake, F12 > Network > filtra por market-probability, copia la URL y guardala en C:\\pingpong\\stake.tok"
httpx.post(f"https://api.telegram.org/bot{tok}/sendMessage", json={"chat_id": chat, "text": txt}, timeout=30)
print("enviado")
