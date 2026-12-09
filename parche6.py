p="model.py"; s=open(p).read()
a="def form_adj(c, pid, ts):"
assert a in s
s=s.replace(a,"def form_adj(c, pid, ts, ratings=None):")
a2="        own, opp = (r[\"r1\"], r[\"r2\"]) if r[\"p1\"] == pid else (r[\"r2\"], r[\"r1\"])"
assert a2 in s
b2="        if ratings is not None:\n            own = ratings.get(r[\"p1\"], BASE); opp = ratings.get(r[\"p2\"], BASE)\n            if r[\"p1\"] != pid:\n                own, opp = opp, own\n        else:\n            own, opp = (r[\"r1\"], r[\"r2\"]) if r[\"p1\"] == pid else (r[\"r2\"], r[\"r1\"])"
s=s.replace(a2,b2)
a3="def feats(c, m, e1, e2):"
assert a3 in s
s=s.replace(a3,"def feats(c, m, e1, e2, ratings=None):")
a4="form_adj(c, m[\"p1_id\"], ts) - form_adj(c, m[\"p2_id\"], ts)"
assert a4 in s
s=s.replace(a4,"form_adj(c, m[\"p1_id\"], ts, ratings) - form_adj(c, m[\"p2_id\"], ts, ratings)")
a5="X.append(feats(c, m, r1, r2))"
assert a5 in s
s=s.replace(a5,"X.append(feats(c, m, r1, r2, ratings))")
open(p,"w").write(s)
print("ok")
