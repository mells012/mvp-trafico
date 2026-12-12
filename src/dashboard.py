"""Panel de monitoreo sencillo (se actualiza cada 3 s)."""
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, render_template_string

app = Flask(__name__)
HHMMSS = "to_char({c} AT TIME ZONE 'America/Guayaquil','HH24:MI:SS')"

PAGE = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="3"><title>Incidentes de transito - Quito (simulado)</title>
<style>
body{font-family:system-ui,sans-serif;margin:24px;background:#f6f7f9;color:#1b1f23}
h1{font-size:20px} h2{font-size:16px;margin-top:28px}
table{border-collapse:collapse;width:100%;background:#fff}
th,td{padding:6px 10px;border-bottom:1px solid #e3e6ea;text-align:left;font-size:14px}
th{background:#eef0f3}
.normal{background:#e8f6ec}.moderado{background:#fff4d6}.alto{background:#ffd9c7}.critico{background:#ffb8b8}
.kpi{display:inline-block;background:#fff;padding:10px 16px;margin-right:10px;border-radius:6px}
</style></head><body>
<h1>Plataforma distribuida de incidentes de transito (datos simulados, Quito)</h1>
<div><span class="kpi">Eventos procesados: <b>{{k.events}}</b></span>
<span class="kpi">Alertas abiertas: <b>{{k.open}}</b></span>
<span class="kpi">Workers activos (ultimos 10 s): <b>{{k.workers}}</b></span></div>

<h2>Alertas abiertas</h2>
<table><tr><th>Via</th><th>Nodo</th><th>Tipo</th><th>Nivel</th><th>Hora evento</th>
<th>Deteccion (ms)</th><th>Entidad sugerida</th><th>Detalle</th><th>Worker</th></tr>
{% for a in open %}<tr class="{{a.level if a.level in ['moderado','alto','critico'] else 'alto'}}">
<td>{{a.road}}</td><td>{{a.sensor_id}}</td><td>{{a.type}}</td><td>{{a.level}}</td><td>{{a.t}}</td>
<td>{{'%.0f'|format(a.detection_ms)}}</td><td>{{a.entity}}</td><td>{{a.description}}</td>
<td>{{a.worker_id}}</td></tr>{% else %}<tr><td colspan="9">Sin alertas abiertas</td></tr>{% endfor %}
</table>

<h2>Estado por nodo (sensor)</h2>
<table><tr><th>Via</th><th>Nodo</th><th>Nivel</th><th>Vel. ventana (km/h)</th><th>Veh. ventana</th><th>Ultimo dato</th></tr>
{% for s in sensors %}<tr class="{{s.level}}"><td>{{s.road}}</td><td>{{s.sensor_id}}</td><td>{{s.level}}</td>
<td>{{'%.1f'|format(s.avg_speed_win)}}</td><td>{{'%.1f'|format(s.avg_count_win)}}</td><td>{{s.t}}</td></tr>
{% endfor %}</table>

<h2>Ultimas alertas resueltas</h2>
<table><tr><th>Via</th><th>Nodo</th><th>Tipo</th><th>Nivel</th><th>Hora evento</th></tr>
{% for a in closed %}<tr><td>{{a.road}}</td><td>{{a.sensor_id}}</td><td>{{a.type}}</td><td>{{a.level}}</td><td>{{a.t}}</td></tr>
{% else %}<tr><td colspan="5">Aun no hay</td></tr>{% endfor %}</table>
</body></html>"""


def q(sql):
    conn = psycopg2.connect(host=os.getenv("PG_HOST", "postgres"), dbname=os.getenv("PG_DB"),
                            user=os.getenv("PG_USER"), password=os.getenv("PG_PASS"))
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql)
            return cur.fetchall()
    finally:
        conn.close()


@app.route("/")
def index():
    t = HHMMSS
    open_ = q(f"""SELECT *, {t.format(c='event_ts')} AS t FROM alerts
                  WHERE status='abierta' ORDER BY event_ts DESC LIMIT 50""")
    closed = q(f"""SELECT *, {t.format(c='event_ts')} AS t FROM alerts
                   WHERE status='resuelta' ORDER BY closed_at DESC LIMIT 10""")
    sensors = q(f"""SELECT DISTINCT ON (sensor_id) sensor_id, road, level, avg_speed_win,
                    avg_count_win, {t.format(c='window_end')} AS t FROM results
                    ORDER BY sensor_id, window_end DESC""")
    k = q("""SELECT (SELECT count(*) FROM events) AS events,
                    (SELECT count(*) FROM alerts WHERE status='abierta') AS open,
                    (SELECT count(DISTINCT worker_id) FROM results
                       WHERE processed_at > now() - interval '10 seconds') AS workers""")[0]
    return render_template_string(PAGE, open=open_, closed=closed, sensors=sensors, k=k)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
