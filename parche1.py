p="signals.py"; s=open(p).read()
v="                est = vivo2.estado_cache(fila[\"sr_id\"])"
n="                est = vivo2.estado_cache(fila[\"sr_id\"])\n                if est == \"caducado\":\n                    print(\"TOKEN CADUCADO: renueva stake.tok\", flush=True)"
assert v in s
open(p,"w").write(s.replace(v,n))
print("ok")
