p="signals.py"; s=open(p).read()
a="INSERT INTO signals(match_id,side,p_model,price,edge,created_at)"
s=s.replace(a, a+",price_mercado")
a2="VALUES(?,?,?,?,?,?)"
assert a2 in s
s=s.replace(a2,"VALUES(?,?,?,?,?,?,?)")
a3="(m[\"id\"], side, p, 1 / p, p * precio - 1, now.isoformat()))"
assert a3 in s
b3="(m[\"id\"], side, p, 1 / p, p * precio - 1, now.isoformat(),\n                       precio if abs(precio - 1 / p) > 1e-9 else None))"
s=s.replace(a3,b3)
open(p,"w").write(s)
print("ok")
