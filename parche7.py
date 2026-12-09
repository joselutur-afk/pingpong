p="model.py"; s=open(p).read()
a="h.p1_id p1,"
assert a in s
s=s.replace(a,"h.p1_id p1, h.p2_id p2,")
open(p,"w").write(s)
print("ok")
