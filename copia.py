import sqlite3, os, glob, datetime
os.makedirs("backups", exist_ok=True)
dst = "backups/data-" + datetime.datetime.now().strftime("%Y%m%d") + ".db"
src = sqlite3.connect("data.db")
out = sqlite3.connect(dst)
src.backup(out)
out.close()
src.close()
print("copia", dst, os.path.getsize(dst))
for f in sorted(glob.glob("backups/data-*.db"))[:-7]:
    os.remove(f)
    print("borrada", f)
