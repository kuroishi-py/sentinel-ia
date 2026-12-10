# Video de la demo · EFT ITY1102

[SENTINEL-IA_demo_EFT.mp4](SENTINEL-IA_demo_EFT.mp4): 5 min 45 s, 1280×720.
Se grabó el 9-12-2026 sobre el sistema local real:
- `docker compose` con la imagen `sentinel-ia:5d3965d` que entregó el CI;
- carga de k6 a 116 tx/s mientras se graba.

No tiene voz: cada escena lleva un subtítulo que dice qué se ve y a qué paso de
testeo corresponde. Si el equipo quiere narrarlo, el texto de cada escena sirve
de guion; la narración se graba encima con cualquier editor.

| Desde | Escena | Qué se ve | Paso de testeo |
|---|---|---|---|
| 0:00 | Portada | Caso y equipo | — |
| 0:08 | Arquitectura | C4 nivel 2: camino síncrono y asíncrono | — |
| 0:20 | Sistema desplegado | `deploy/desplegar_local.sh` y `docker compose ps`: 8 servicios con la imagen del CI | 4 · entorno |
| 0:30 | CI/CD | GitHub Actions: pruebas, imagen y entrega de la imagen en verde | 10 · mejora continua |
| 0:44 | Toma de cuenta | 4 compras desde un dispositivo nuevo en el extranjero: REJECT en ~2 ms | 6 · punta a punta |
| 1:00 | Explicación | Gráfico y tabla SHAP del caso creado por el shap-worker a partir del evento en RabbitMQ | 6 · punta a punta |
| 1:30 | Prueba de tarjeta | Las primeras sondas se aprueban; con la velocidad, rechazo | 7 · modelo |
| 1:58 | Calidad del modelo | Precision, recall y PR-AUC frente al benchmark ULB y al motor de reglas; importancia SHAP y matriz de confusión | 7 · modelo |
| 2:22 | API documentada | Swagger, OpenAPI 3.1 | — |
| 2:32 | Consumo de la API | Colección de Postman: 200, 401, 401, APPROVE, idempotencia, 422 y 404 | 6 · integración |
| 2:48 | Seguridad | `pytest -m e2e` (6 pasan) y `verificar_seguridad.py` (12 controles OK) | 9 · seguridad |
| 3:03 | Pruebas | ruff y 113 pruebas unitarias y de integración | 5 · unitarias |
| 3:15 | RabbitMQ | Mensajes publicados y entregados a 116/s; cola `shap.cases` | 6 · integración |
| 3:33 | Carga | Grafana: 116 req/s, p99 interno de 4,8 ms, 0,00% degradadas | 8 · carga |
| 3:49 | Resiliencia | Se apaga el shap-worker: los pagos siguen y la cola «Esperando explicación» sube a más de 1.200 | 9 · resiliencia |
| 4:15 | Alerta | Prometheus: `ExplicacionesSinConsumidor` pasa de pendiente a disparada; se levanta el worker | 9 · resiliencia |
| 5:10 | Diez pasos | La tabla de [TESTEO_10_PASOS.md](../TESTEO_10_PASOS.md), con la evidencia de cada paso | 1 a 10 |
| 5:30 | Cierre | Resultados | — |

**Pasos de testeo en el video:**
- **En vivo:** los pasos 4 a 10.
- **Solo en la tabla de la escena 5:10:** los pasos 1 a 3 (planificación, análisis de riesgos y diseño de casos). Son documentos, no ejecuciones; su evidencia está en el repositorio.

Los tiempos de la tabla son aproximados.

**Cómo se grabó.** [grabar_video.py](grabar_video.py) recorre las páginas con
Playwright (WebKit) y graba la sesión:
- la consola, Swagger, RabbitMQ, Grafana y Prometheus son las páginas reales del sistema;
- las escenas de terminal muestran las salidas de [salidas/](salidas/), capturadas en vivo minutos antes;
- se pasó a MP4 con ffmpeg (H.264, CRF 24).
