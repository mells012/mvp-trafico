# MVP – Plataforma distribuida de incidentes de tránsito (Quito, datos simulados)

Grupo G_DIST_8 · Simulador Python → RabbitMQ → N workers Python → PostgreSQL → panel web.
No se conecta a cámaras, semáforos ni sistemas de la EPMMOP: los "nodos" son sensores simulados.

## Requisitos (Windows)
- Docker Desktop (con WSL2 activado) y PowerShell.

## Ejecución rápida
```powershell
cd mvp-trafico
docker compose up -d --build rabbitmq postgres dashboard
docker compose up -d --scale worker=3 worker
docker compose run --rm simulator
```
- Panel: http://localhost:8000
- RabbitMQ: http://localhost:15672 (traffic / traffic_pass)
- Logs de alertas: `docker compose logs -f worker`

## Variables del simulador (docker-compose.yml o `-e`)
`SENSORS_PER_ROAD`, `INTERVAL` (s entre lecturas), `DURATION` (s), `P_CONGESTION`, `P_ACCIDENT`,
`DUP_PROB` (duplicados), `SEED` (reproducibilidad).

## Reglas de detección (parámetros configurables en el worker)
| Tipo | Regla |
|---|---|
| Congestión moderada/alta | Ventana de los últimos 3 eventos del sensor (por marca de tiempo): conteo ≥ 35 y velocidad < 25 km/h (moderada) o < 15 km/h (alta). |
| Posible accidente (crítico) | Caída brusca: evento previo ≥ 30 km/h y evento actual ≤ 5 km/h. |
| Cierre de alerta | Congestión: ventana vuelve a normal. Accidente: velocidad ≥ 25 km/h. |

Cada alerta indica vía, nodo (sensor) afectado, nivel y una entidad sugerida **simulada**.

## Experimento: centralizado vs distribuido (misma carga, mismo SEED)
```powershell
.\run_experimento.ps1 -Workers 1 -Sensors 20 -Interval 0.5 -Duration 60   # centralizado
.\run_experimento.ps1 -Workers 3 -Sensors 20 -Interval 0.5 -Duration 60   # distribuido
```
Carga progresiva: repetir subiendo `-Sensors` (10, 20, 40, 80) o bajando `-Interval`.
Repetir cada prueba (p. ej. 3 veces) y promediar.

Prueba de falla (tolerancia): con 3 workers y la simulación en curso, en otra terminal:
```powershell
docker ps -q --filter "name=worker" | Select-Object -First 1 | ForEach-Object { docker kill $_ }
```
Al terminar, `metrics.py` debe mostrar 0 eventos perdidos (los mensajes sin ack vuelven a la cola
y el `event_id` evita duplicados).

## Mapeo a los indicadores del documento
| Indicador | Dónde se mide |
|---|---|
| Tiempo de respuesta (−30 %) | `latency_ms` = procesado − marca de tiempo del evento (media/p50/p95) |
| Eventos pendientes | Cola `eventos_trafico` vía API de RabbitMQ (al cierre) |
| Capacidad (ev/s) | procesados / tiempo hasta el último procesado |
| CPU < 80 % | `docker stats` (se imprime en el script) |
| Alerta < 5 s | `detection_ms` en tabla `alerts` |
| Sin pérdida ante falla | generados vs. procesados (`sim_runs` vs `events`) |

## Limitaciones a declarar
- `WORK_MS` (15 ms) simula el costo de procesamiento por evento; sin él, un solo worker casi no se satura.
  Declararlo en el protocolo y usar el mismo valor en ambos modelos.
- Todos los contenedores comparten el hardware del equipo: las mediciones son comparativas, no de producción.
- Los datos simulados no representan por completo el tráfico real; los umbrales deben calibrarse en una etapa futura.
