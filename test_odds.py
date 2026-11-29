import asyncio, httpx
from dotenv import load_dotenv
load_dotenv()
from odds import refresh
from db import conn

async def m():
    async with httpx.AsyncClient() as cl:
        print("emparejados", await refresh(cl))
    c = conn()
    for r in c.execute("""SELECT o.match_id, a.name, b.name, o.p1, o.p2
                          FROM odds o JOIN matches m ON m.id=o.match_id
                          JOIN players a ON a.id=m.p1_id JOIN players b ON b.id=m.p2_id
                          LIMIT 8"""):
        print(dict(r))

asyncio.run(m())
