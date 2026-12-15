# Proceso de testeo en diez pasos · EFT ITY1102

**Equipo 7** · Martínez · Farenden · Peña y Lillo · Pavón

La EFT pide aplicar un proceso de testeo en diez pasos y mostrar al menos ocho
en el video. El [video](video/README.md) muestra en vivo los pasos 4 a 10; los
pasos 1 a 3 son documentos y aparecen en la tabla del minuto 5:10. Este documento ordena las pruebas de SENTINEL-IA según ese
proceso; cada paso tiene su evidencia en el repositorio.

> **Nota del equipo:** los nombres de los pasos son una adaptación de un
> proceso estándar de pruebas (planificar, analizar, diseñar, preparar,
> ejecutar, reportar), con los pasos propios de un sistema de IA. Si la guía
> del curso usa otros nombres u otro orden, hay que ajustar la columna "Paso";
> la evidencia no cambia.

| # | Paso | Qué hicimos | Evidencia | En el video |
|---|---|---|---|---|
| 1 | Planificación y criterios de aceptación | Los objetivos medibles salen de la EP2: p99 < 100 ms en la pasarela y < 30 ms interno (RNF1), 116 tx/s (RNF4), errores < 1%, menos falsos positivos que el motor de reglas (RNF7) | [RESULTADOS.md](RESULTADOS.md) §2.1 | En la tabla (5:10) |
| 2 | Análisis de requisitos y riesgos | Qué puede fallar en un sistema de IA: diferencia entre las features de entrenamiento y de servicio (RT2), sesgo del simulador, evasión del modelo, caída de Redis o RabbitMQ, número de tarjeta en un campo (RT8) | [arc42 §11](arc42/SENTINEL-IA_arc42.md#11-riesgos-y-deuda-técnica), issue #1 | En la tabla (5:10) |
| 3 | Diseño de casos de prueba | 26 casos (CP-01 a CP-23, CP-20b, CP-25 y CP-26), cada uno trazado a un requisito o a un riesgo | [EVIDENCIAS.md §2.3](EVIDENCIAS.md#23-testing-y-calidad--ie10) | En la tabla (5:10) |
| 4 | Preparación de datos y entorno | Partición temporal (14 días que el modelo nunca vio), benchmark con 284.807 transacciones reales de la ULB, 20.000 usuarios con historia para la carga y escenarios reproducibles (`src/demo/scenarios.py`). Entorno: `docker compose` con Redis y RabbitMQ reales y CA local de TLS | [RESULTADOS.md §1](RESULTADOS.md#1-modelo), `src/demo/seed.py` | Sí |
| 5 | Pruebas unitarias | Guardrails, política, cuota, features, telemetría y modelo, sin servicios externos | `pytest`: 113 pasan · [pruebas_unitarias_integracion.txt](evidencias/pruebas_unitarias_integracion.txt) | Sí |
| 6 | Pruebas de integración e interoperabilidad | API con Redis real, paridad entre Redis y memoria (CP-20), y 6 pruebas de punta a punta (CP-23): TLS → API → Redis → RabbitMQ → worker → caso. Más la colección de Postman (7 solicitudes) | [pruebas_e2e.txt](evidencias/pruebas_e2e.txt), [colección de Postman](defensa/SENTINEL-IA.postman_collection.json) | Sí |
| 7 | Validación del modelo de IA | Precision 0,87 y recall 0,83 en los 14 días de prueba; 63 alertas falsas contra 6.396 del motor de reglas; mismo orden de métricas con fraude real (ULB); monotonía (CP-21); SHAP exacto (CP-22); un sesgo encontrado y corregido (pasajes de micro) | [RESULTADOS.md §1.2 y §1.4](RESULTADOS.md#12-métricas-sobre-los-14-días-de-prueba-70732-tx-510-fraudes) | Sí |
| 8 | Pruebas de rendimiento y carga | k6 a 116 tx/s durante 3 min (p99 4,5 ms, 0% errores); capacidad de 1 vCPU (375 req/s) y de 0,5 vCPU; modelo en la API frente a SageMaker (28 contra 660 ms) | [RESULTADOS.md §2](RESULTADOS.md#2-rendimiento), [carga_k6_pico.txt](evidencias/carga_k6_pico.txt) | Sí |
| 9 | Pruebas de seguridad y resiliencia | TLS 1.3 con 1.2 rechazado, 401 sin clave, 422 con un número de tarjeta, `/metrics` oculto (`scripts/verificar_seguridad.py`); 857 req/s de un cliente → 429 sin errores; Redis caído → degradada, nunca aprobada (CP-19); shap-worker apagado → alerta a los 40 s | [seguridad_tls_autenticacion.txt](evidencias/seguridad_tls_autenticacion.txt), [monitoreo_prometheus_grafana.txt](evidencias/monitoreo_prometheus_grafana.txt) | Sí |
| 10 | Registro de defectos, regresión y mejora continua | Cada defecto encontrado quedó con su corrección y, casi siempre, con un caso que lo cubre. La CI corre ruff, las 113 pruebas, el control del modelo versionado y promtool en cada cambio; el deploy vuelve solo al commit anterior si la API no sirve el modelo aprobado | [RESULTADOS.md §3](RESULTADOS.md#3-lo-que-encontraron-las-pruebas-y-cómo-se-resolvió), `.github/workflows/ci.yml` | Sí |

## Defectos que encontraron las pruebas (paso 10)

| Defecto | Lo encontró | Corrección | Cubierto por |
|---|---|---|---|
| Redis lento devolvía 500 | Carga (paso 8) | Degrada en vez de fallar | CP-19 |
| XGBoost abría un hilo por núcleo: p99 interno de 62 ms | Carga (paso 8) | Un hilo por proceso: 3,5 ms | `OMP_NUM_THREADS=1` en la imagen |
| El script de carga medía 730 req/s y contaba los 429 como éxito | Revisión de la carga (paso 8) | Perfiles `pico` y `capacidad` | `load/locustfile.py` |
| El modelo rechazaba pasajes de micro desde un celular nuevo | Validación del modelo (paso 7) | Se corrigió el simulador y se reentrenó: ahora puntúa 0,18 | Sin prueba automática; verificado a mano ([RESULTADOS.md §1.4](RESULTADOS.md#14-un-sesgo-que-se-encontró-y-se-corrigió)) |
| La API key quedaba en el log del borde | Revisión de logs (paso 9) | Filtro en el Caddyfile | `logs_servicios.txt` |
| Las features de velocidad no tenían efecto | Integración (paso 6) | Ventanas reales en Redis | CP-20 |
| Prometheus veía a un worker al azar | Monitoreo (paso 9) | `/metrics` suma los 2 workers | CP-26 |
| Sin modelo, el deploy se daba por bueno | Prueba del deploy (paso 10) | Se verifica la versión del modelo aprobado | Rollback probado |

## Cómo correr cada paso

```bash
pytest                                              # pasos 5 y 6 (unitarias e integración)
docker compose up -d --build                        # entorno (paso 4)
SENTINEL_E2E_URL=https://localhost:8443 pytest -m e2e   # paso 6, punta a punta
docker compose exec api python -m src.demo.seed --users 20000
docker compose --profile carga run --rm k6          # paso 8
python scripts/verificar_seguridad.py               # paso 9
```

Las métricas del modelo (paso 7) se ven en la consola, en `?vista=modelo`.
