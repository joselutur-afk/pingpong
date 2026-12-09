p="signals.py"; s=open(p).read()
a="                    if mp > 0.617:"
assert a in s
s=s.replace(a,"                    if mp > 0.90:")
a2="                    precio = 1 / (mp * 1.08)\n                    if precio < 1.50:\n                        continue"
assert a2 in s
s=s.replace(a2,"                    precio = 1 / (mp * 1.08)")
open(p,"w").write(s)
print("ok")
