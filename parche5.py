p="signals.py"; s=open(p).read()
a="                    if mp >= p / 1.0908:"
assert a in s
b="                    if mp > 0.617:\n                        continue\n                    if p - mp < 0.01:"
s=s.replace(a, b)
open(p,"w").write(s)
print("ok")
