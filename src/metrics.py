"""Calcula los indicadores del documento a partir de la ultima corrida."""
import os, json, base64, urllib.request
import psycopg2

db = psycopg2.connect(host=os.getenv("PG_HOST", "postgres"), dbname=os.getenv("PG_DB"),
                      user=os.getenv("PG_USER"), password=os.getenv("PG_PASS"))
cur = db.cursor()


def one(sql):
    cur.execute(sql)
    return cur.fetchone()


run = one("SELECT generated, duplicates_sent, started_at, EXTRACT(EPOCH FROM (finished_at-started_at)) "
          "FROM sim_runs ORDER BY id DESC LIMIT 1")
if not run:
    raise SystemExit("No hay corridas registradas (sim_runs vacia).")
generated, dups, started, sim_secs = run
processed = one("SELECT count(*) FROM events")[0]
lat = one("""SELECT avg(latency_ms), percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms),
             percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms), max(latency_ms) FROM results""")
cur.execute("SELECT EXTRACT(EPOCH FROM (max(processed_at) - %s)) FROM results", (started,))
span = cur.fetchone()[0] or 1
det = one("""SELECT count(*), avg(detection_ms), max(detection_ms),
             count(*) FILTER (WHERE detection_ms < 5000) FROM alerts""")
cur.execute("SELECT worker_id, count(*) FROM results GROUP BY 1 ORDER BY 1")
per_worker = cur.fetchall()

pending = unacked = "n/d"
try:
    req = urllib.request.Request("http://rabbitmq:15672/api/queues/%2F/eventos_trafico")
    tok = base64.b64encode(f"{os.getenv('RABBIT_USER')}:{os.getenv('RABBIT_PASS')}".encode()).decode()
    req.add_header("Authorization", "Basic " + tok)
    info = json.load(urllib.request.urlopen(req, timeout=5))
    pending, unacked = info["messages_ready"], info["messages_unacknowledged"]
except Exception as ex:
    print("(no se pudo consultar la cola:", ex, ")")

print("=== RESULTADOS DE LA CORRIDA ===")
print(f"Eventos unicos generados : {generated}   (duplicados enviados: {dups})")
print(f"Eventos procesados       : {processed}")
print(f"Eventos perdidos         : {generated - processed}")
print(f"Pendientes en cola       : {pending} (sin ack: {unacked})")
print(f"Capacidad de procesamiento: {processed / span:.1f} eventos/s "
      f"(carga generada: {generated / max(sim_secs, 1):.1f} ev/s)")
print(f"Tiempo de respuesta (ms) : media={lat[0] or 0:.0f}  p50={lat[1] or 0:.0f}  "
      f"p95={lat[2] or 0:.0f}  max={lat[3] or 0:.0f}")
print(f"Alertas generadas        : {det[0]}  | deteccion media={det[1] or 0:.0f} ms, "
      f"max={det[2] or 0:.0f} ms, <5 s: {det[3]}/{det[0]}")
print("Eventos por worker       :", {w: n for w, n in per_worker})
