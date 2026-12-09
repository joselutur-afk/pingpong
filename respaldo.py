import os, glob, sqlite3, datetime as d
os.makedirs("respaldos", exist_ok=True)
nombre = "respaldos/data-" + d.datetime.now().strftime("%Y%m%d") + ".db"
s = sqlite3.connect("data.db")
t = sqlite3.connect(nombre)
s.backup(t)
t.close()
s.close()
f = sorted(glob.glob("respaldos/data-*.db"))
for x in f[:-7]:
    os.remove(x)
print("respaldo", nombre, "total", len(f))
