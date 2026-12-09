p="informe.py"; s=open(p).read()
a="SELECT s.side, MIN(s.price) price,"
assert a in s
s=s.replace(a,"SELECT s.side, MIN(s.price) price, MAX(s.price_mercado) pm,")
a2="        if gano: g += 1; b += STAKE * (r[\"price\"] * 1.01 - 1)"
assert a2 in s
s=s.replace(a2,"        pr = r[\"pm\"] if r[\"pm\"] else r[\"price\"] * 1.01\n        if gano: g += 1; b += STAKE * (pr - 1)")
a3="    eur = STAKE * (r[\"price\"] * 1.01 - 1) if gano else -STAKE"
assert a3 in s
s=s.replace(a3,"    pr = r[\"pm\"] if r[\"pm\"] else r[\"price\"] * 1.01\n    eur = STAKE * (pr - 1) if gano else -STAKE")
open(p,"w").write(s)
print("ok")
