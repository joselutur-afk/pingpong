p="backfill.py"; s=open(p).read()
v="    asyncio.run(main(date.fromisoformat(sys.argv[1]), date.fromisoformat(sys.argv[2])))"
n="    if len(sys.argv) >= 3:\n        a, b = date.fromisoformat(sys.argv[1]), date.fromisoformat(sys.argv[2])\n    else:\n        a = date.today(); b = a + timedelta(days=1)\n    asyncio.run(main(a, b))"
assert v in s
open(p,"w").write(s.replace(v,n))
print("ok")
