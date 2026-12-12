"""Crea el esquema si no existe (para Render, donde no hay initdb.d)."""
import os, time
import psycopg2

SQL = open(os.path.join(os.path.dirname(__file__), "init.sql"), encoding="utf-8").read()

for _ in range(30):
    try:
        db = psycopg2.connect(host=os.getenv("PG_HOST", "postgres"), dbname=os.getenv("PG_DB"),
                              user=os.getenv("PG_USER"), password=os.getenv("PG_PASS"))
        break
    except Exception as ex:
        print("esperando PostgreSQL:", ex, flush=True)
        time.sleep(2)
else:
    raise SystemExit(1)

with db, db.cursor() as cur:
    cur.execute("SELECT to_regclass('public.events')")
    if cur.fetchone()[0] is None:
        cur.execute(SQL)
        print("esquema creado", flush=True)
    else:
        print("esquema ya existe", flush=True)
