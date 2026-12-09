<!--
Documentacion arc42 e informe tecnico de la EFT (ITY1102).
PDF: python scripts/generar_informe.py --fuente docs/arc42/SENTINEL-IA_arc42.md
Las cifras salen de docs/RESULTADOS.md y docs/evidencias/: si se vuelve a
medir, actualizar los tres. Los [COMPLETAR: ...] se reemplazan desde
docs/informe/portada.local.json (no se versiona) o a mano.
-->

# SENTINEL-IA · Documentación arc42 e informe técnico

**Evaluación Final Transversal · ITY1102 Arquitectura de Sistemas de Inteligencia Artificial** · Caso 3: detección de fraude financiero

| | |
|---|---|
| Equipo 7 | Martínez · Farenden · Peña y Lillo · Pavón |
| Docente y sección | [COMPLETAR: docente y sección] |
| Fecha | [COMPLETAR: fecha de entrega] |
| Repositorio | https://github.com/kuroishi-py/sentinel-ia |
| Versión del modelo | `v1.0.0-sim`, SHA-256 `bf46a588…` |

## Dónde está cada apartado de la pauta

| Apartado del informe (pauta EFT) | Indicador | Sección arc42 |
|---|---|---|
| 1.1 Introducción, objetivos, coherencia, stakeholders y restricciones | IE1, IE2 | 1 y 2 |
| 1.2 Diagrama de contexto (C4 nivel 1), interfaces, usuarios y flujo de datos | IE9, IE22 | 3 |
| 1.3 Arquitectura seleccionada, tecnologías, patrones, principios y alternativas | IE11, IE2 | 4 |
| 1.4 Diagramas C4 (cuatro niveles) y relaciones entre componentes | IE9 | 5 |
| 1.5 Flujos de entrenamiento, predicción y consumo; infraestructura y CI/CD | IE17, IE13, IE7 | 6 y 7 |
| 1.6 CPU/GPU/TPU, dimensionamiento, costos, seguridad, monitoreo y observabilidad | IE4, IE9, IE15 | 7.3 y 8 |
| 1.7 Decisiones clave y requisitos de calidad | IE11, IE2 | 9 y 10 |
| 1.8 AIaaS (SageMaker), integración del modelo y comunicación entre servicios | IE19, IE21 | 6.4 y 9 (D2) |
| 1.9 Riesgos con mitigación y referencias APA | IE23 | 11 y Referencias |
| Testing en diez pasos | IE23 | 10.3 y [TESTEO_10_PASOS.md](../TESTEO_10_PASOS.md) |

**Retroalimentación del docente.**
- EP1: sin observaciones.
- EP2: [COMPLETAR: observaciones del docente en la EP2 y qué se cambió por cada una].
- EFT: la demo de la defensa corre en el sistema local (`docker compose`). El despliegue en AWS de la EP3 (EC2 y SageMaker, 27-11-2026) queda como evidencia medida. [COMPLETAR: confirmar con lo indicado por el docente].

## 1. Introducción y objetivos

### 1.1 El caso

Una fintech de pagos procesa 1.000.000 de transacciones con tarjeta al día, con
picos de 116 por segundo. Hoy un motor de reglas decide qué pago es sospechoso,
y marca un 40% de falsos positivos: bloquea a clientes legítimos y satura a los
analistas de fraude. La pasarela de pagos espera la decisión 100 ms como
máximo; si no llega, corta a los 80 ms.

### 1.2 Objetivos del sistema de IA

SENTINEL-IA califica cada transacción antes de autorizarla y responde
**aprobar, revisar o rechazar**. Los casos dudosos llegan a Fraud Ops con la
explicación de por qué.

| Objetivo (EP2) | Meta | Medido |
|---|---|---|
| RNF1 · Latencia | p99 < 100 ms en la pasarela, < 30 ms interno | 4,5 ms y 3,6 ms a 116 tx/s (local); 28 ms en AWS |
| RNF4 · Capacidad | 116 tx/s de pico | 375 req/s por vCPU con p99 < 30 ms |
| RNF5 · Explicación | Cada revisión y rechazo, explicado | TreeSHAP exacto por caso (CP-22) |
| RNF7 · Falsos positivos | Menos que el motor de reglas | 63 alertas falsas contra 6.396, mismos datos |

### 1.3 Coherencia entre objetivos de la empresa y la solución

La empresa quiere menos fricción para el cliente legítimo **sin dejar pasar
más fraude**. Cada pieza responde a eso:
- **Menos bloqueos injustos:** el modelo baja las alertas falsas 100 veces, y el 99,4% de los pagos pasa sin fricción.
- **No perder fraude:** el umbral de revisión (0,45) recupera recall 0,875, con un analista en el medio.
- **Que el analista decida rápido:** cada caso trae el motivo en su idioma («compra en el extranjero», «dispositivo nuevo»), no «V14 aportó 0,31».
- **No cortar pagos:** el sistema degrada en vez de caerse. Ante una falla, la decisión va a revisión y nunca se aprueba a ciegas.
- **Costo razonable:** USD 1.982 al mes, el 4,8% del fraude anual que se busca contener (estimación EP2).

### 1.4 Stakeholders

| Stakeholder | Qué espera | Cómo lo cubre la arquitectura |
|---|---|---|
| Tarjetahabientes | Que su pago no se bloquee sin razón | Menos falsos positivos; latencia invisible |
| Equipo de pagos (pasarela) | Una decisión en < 100 ms, siempre | Modelo en memoria, corte a 60 ms con decisión degradada |
| Analistas de Fraud Ops | Casos con su motivo | shap-worker y consola |
| Riesgo y cumplimiento (PCI-DSS) | Que el sistema no toque números de tarjeta | Solo tokens (RT8); InputGuard rechaza un PAN |
| Plataforma y SRE | Operar, escalar y saber qué pasa | Contenedores, Prometheus, Grafana, alertas, CI/CD |
| Dirección | Costo acorde al fraude evitado | 4,8% del fraude anual; −57% en la API con la capacidad medida |

## 2. Restricciones

| Restricción | Origen | Efecto en el diseño |
|---|---|---|
| 100 ms de presupuesto (corte a 80 ms) | Pasarela | El modelo vive dentro de la API; la explicación va aparte |
| RT2 · Mismas features en entrenamiento y servicio | EP2 | `compute_features` compartida; CP-20b lo verifica |
| RT5 · Contenedores inmutables | EP2 | Raíz de solo lectura y `no-new-privileges` |
| RT8 · Sin PAN (fuera de alcance PCI-DSS) | Cumplimiento | Contrato con tokens; Luhn en todos los campos |
| Sin datos reales con features con nombre | Datos públicos | Modelo de servicio con historia simulada y benchmark con la ULB |
| AWS Academy: `us-east-1`, sin la red de producción | Entorno | EC2 con `docker compose` en vez de ECS, ALB y PrivateLink |
| Plazo y presupuesto académicos | Curso | Demo en local; AWS medido en la EP3 por USD 0,03 |

## 3. Contexto y alcance

![Figura 1. C4 nivel 1: contexto de SENTINEL-IA.](../diagramas/c4_1_contexto.png)

### 3.1 Interfaces externas y usuarios

| Interfaz | Quién la usa | Protocolo y contrato |
|---|---|---|
| `POST /v1/score` | Pasarela de pagos | HTTPS TLS 1.3, `X-API-Key`, OpenAPI 3.1 en `/docs` |
| Consola de Fraud Ops | Analistas | HTTPS; casos, escenarios y calidad del modelo |
| Grafana y Prometheus | Plataforma y SRE | HTTP en el equipo; Grafana detrás de contraseña en AWS |
| Endpoint de SageMaker | decision-api (opcional) | `invoke_endpoint`, CSV con las 11 features |

### 3.2 Flujo general de datos

1. La pasarela envía la transacción **tokenizada**: `id_tx`, `user_token`, comercio, monto, país, dispositivo y hora.
2. decision-api lee el historial del usuario en Redis, arma 11 features, puntúa con XGBoost y aplica la política.
3. La pasarela recibe solo la decisión, el score y los códigos de razón.
4. La decisión se publica como evento en `decision.v1`. Para revisiones y rechazos, shap-worker calcula la explicación y crea el caso.
5. Prometheus lee las métricas de la API y de RabbitMQ y Grafana las muestra.

## 4. Estrategia de solución

### 4.1 Arquitectura seleccionada

**Microservicios en contenedores, con un camino síncrono mínimo y un camino
asíncrono por eventos.**
- **Síncrono:** borde TLS → decision-api → Redis. Solo lo que la decisión necesita.
- **Asíncrono:** evento → RabbitMQ → shap-worker → caso. Lo caro, fuera de la ruta del pago.

### 4.2 Tecnologías y por qué

| Pieza | Tecnología | Motivo |
|---|---|---|
| Modelo | XGBoost 2.1 (gradient boosting) | Estado del arte en datos tabulares; < 1 ms en CPU; TreeSHAP exacto |
| API | FastAPI + gunicorn (2 workers uvicorn) | Asíncrona, contrato OpenAPI automático |
| Feature store | Redis 7.4 (ElastiCache Valkey en AWS) | Lectura < 1 ms; ventanas por ZSET; una pipeline por decisión |
| Bus | RabbitMQ 3.13 (Kinesis en el diseño) | Desacopla la explicación; lo nombra la pauta |
| Explicación | SHAP (TreeSHAP) | Exacto en modelos de árboles |
| Borde | Caddy 2.8 (ALB con mTLS en AWS) | TLS 1.3 y certificados automáticos |
| Consola | Streamlit | Rápida de construir para la demo |
| Observabilidad | Prometheus 2.55 + Grafana 11.3 (+ CloudWatch en AWS) | Métricas, tablero y alertas estándar |
| AIaaS | SageMaker Serverless Inference | Pedido por la pauta; medido contra la alternativa |
| CI/CD | GitHub Actions | Test, build y deploy en cada cambio a `main` |

### 4.3 Principios de diseño: grado de cumplimiento y alternativas

| Principio | Cumplimiento | Evidencia | Alternativa considerada y su impacto |
|---|---|---|---|
| Escalabilidad | Cumple | 375 req/s por vCPU; 3 tareas con margen de 9 veces | Escalar por CPU con tareas de 0,5 vCPU: −57% de costo, margen de 20% frente a 30 ms |
| Flexibilidad | Cumple | `SCORER_BACKEND=local\|sagemaker`; transporte aislado en `publisher.py` | Modelo solo en SageMaker: más simple de versionar, pero p99 de 660 ms |
| Seguridad | Cumple | TLS 1.3, API key, Luhn, cuota, contenedores endurecidos, modelo verificado por SHA-256 | mTLS en el ALB (diseño EP2): más fuerte, no disponible en el laboratorio |
| Observabilidad | Cumple | Prometheus, Grafana, 6 alertas, CloudWatch | Solo CloudWatch: suficiente en AWS, pero no sirve para la demo local |
| Confiabilidad | Cumple | Degradación probada (CP-19), idempotencia, rollback en el deploy | Fallar cerrado (rechazar todo ante una falla): más seguro, pero corta pagos |

## 5. Vista de bloques de construcción

### 5.1 Nivel 2: contenedores

![Figura 2. C4 nivel 2: contenedores, con el dimensionamiento medido y el equivalente en AWS.](../diagramas/c4_2_contenedores.png)

### 5.2 Nivel 3: componentes de decision-api

![Figura 3. C4 nivel 3: componentes de decision-api en el orden del camino síncrono.](../diagramas/c4_3_componentes.png)

El orden importa: **primero lo que rechaza barato** (clave, cuota,
guardrail, idempotencia) y **al final lo caro** (features, modelo, política).
La publicación ocurre fuera de la ruta crítica.

### 5.3 Nivel 4: código

![Figura 4. C4 nivel 4: interfaces e implementaciones que dan la flexibilidad.](../diagramas/c4_4_codigo.png)

Tres contratos (`Protocol`) permiten cambiar una pieza sin tocar el resto:
- `Scorer` cambia dónde corre el modelo.
- `FeatureState` cambia entre Redis y memoria.
- `Publisher` cambia el transporte de eventos.

`compute_features` es una función pura que comparten la API y el entrenamiento.

## 6. Vista de ejecución

### 6.1 Entrenamiento

1. `src/training/simulate.py` genera 70 días de historia: 4.000 usuarios, 300 comercios, 315.503 transacciones y 0,60% de fraude. Incluye legítimos parecidos al fraude: viajes, cambio de celular, compras grandes y pasajes.
2. Cada transacción se reproduce por `compute_features` sobre el feature store en memoria: las mismas features que verá la API.
3. Partición temporal: 21 días de referencia (riesgo por comercio), 35 de entrenamiento (los últimos 7 para parada temprana) y 14 de prueba.
4. XGBoost con restricciones monotónicas y `scale_pos_weight` 166,1; resultan 299 rondas.
5. El artefacto se publica con su SHA-256, su metadata y sus métricas. La CI reentrena en cada cambio y compara las métricas con tolerancia.

### 6.2 Predicción

![Figura 5. Secuencia de una decisión: camino síncrono, ramas de rechazo y degradación, y camino asíncrono.](../diagramas/ep3_secuencia.png)

### 6.3 Consumo de la API y de los resultados

- **Pasarela:** recibe `decision`, `score`, `reason_codes` y `latency_ms`. **Nunca recibe la explicación**: devolver los aportes de cada feature facilitaría extraer el modelo.
- **Fraud Ops:** recibe el caso con el valor y el aporte SHAP de cada feature. En una toma de cuenta: compra en el extranjero (+5,3), dispositivo nuevo (+4,3), comercio con 9,6% de fraude histórico (+2,6).
- **Interpretabilidad para la decisión:** el analista ve por qué; la empresa elige el umbral según el costo de cada error. Pasar de 0,80 a 0,90 evita 18 de 63 falsas alarmas y deja pasar 10 de 510 fraudes.

### 6.4 Integración con la plataforma AIaaS (SageMaker)

El mismo `model.json`, verificado por SHA-256, se publicó sin reentrenar en el
endpoint Serverless `sentinel-ia-20261127-1928`: contenedor XGBoost 1.7-1,
2 GB, concurrencia máxima 20, escala a cero. En tres escenarios dio el mismo
score que la API.

Comparación a 116 tx/s durante 2 minutos, desde una EC2 `t3.medium`,
cambiando solo `SCORER_BACKEND`:

| Backend | p50 | p95 | p99 | Errores | Degradadas a revisión |
|---|---|---|---|---|---|
| Modelo en la API | 3,16 ms | 8,42 ms | **28,19 ms** | 0% | 0 |
| Endpoint de SageMaker | 42,74 ms | 255,08 ms | **659,72 ms** | 0% | 2.946 (21%) |

El modelo tarda unos 2 ms en el endpoint (`ModelLatency`); el resto es red,
sobrecarga y arranque en frío. Conclusión en la decisión D2 (sección 9).

## 7. Vista de despliegue

### 7.1 Local (la demo de la EFT)

Un `docker compose up -d --build` levanta los 8 servicios de la Figura 2 en una
red interna. Solo se publican hacia el equipo:

| Servicio | Dirección |
|---|---|
| Borde, API | https://localhost:8443 |
| Borde, consola | https://localhost:8444 |
| Grafana | http://localhost:3000 |
| Prometheus | http://localhost:9090 |

Prometheus y Grafana escuchan solo en 127.0.0.1.

### 7.2 AWS (EP3) y disponibilidad

**Lo desplegado en AWS Academy** (`us-east-1`):
- una EC2 `t3.medium` con rol `LabRole`, IMDSv2 y el mismo compose;
- certificados de Let's Encrypt sobre `sslip.io`;
- logs en CloudWatch (`/sentinel-ia/*`);
- el endpoint de SageMaker.

**Diseño de producción (EP2), en `sa-east-1`:**
- ECS Fargate con 3 tareas en 3 zonas de disponibilidad;
- ALB con mTLS, ElastiCache Valkey y Kinesis.

Con una zona caída, 2 tareas de 0,5 vCPU mantienen p99 de 24,2 ms.

### 7.3 Infraestructura computacional y dimensionamiento

**CPU, GPU o TPU.**
- **Inferencia:** CPU. XGBoost sobre 11 features predice una fila en menos de 1 ms. Una GPU o una TPU no aceleran una predicción por solicitud y sumarían costo y latencia de transferencia.
- **Entrenamiento:** también en CPU, con el método `hist` sobre ~315 mil filas.
- **Explicación:** TreeSHAP en CPU, en el worker.

| Recurso | Supuesto EP2 | Medido | Decisión |
|---|---|---|---|
| Capacidad por tarea de 1 vCPU | 120 req/s | 375 req/s con p99 25,4 ms | Mínimo de 3 tareas por alta disponibilidad, no por carga |
| Tarea de 0,5 vCPU | — | p99 22,5 ms a 39 tx/s; 24,2 ms con una zona caída | Propuesta: −57% en la API |
| Memoria | 0,45 GB por proceso | 229 MB por worker, 284 MiB por tarea | Tareas de 1 GB alcanzan |
| Redis | — | 256 MB con LRU | 20.000 perfiles cargados en 2 s |
| Pico del caso | 116 tx/s | 0% errores, 0 degradadas, 99,4% aprobadas | — |

**Costos** (AWS Pricing Calculator, Anexo F de la EP2; SageMaker con los precios
oficiales al 27-11-2026):

| Partida | USD al mes |
|---|---|
| Sistema completo, diseño EP2 (1.000.000 tx/día) | 1.982 |
| decision-api, EP2: 3,5 tareas de 1 vCPU | 173,59 |
| decision-api, propuesta: 3 tareas de 0,5 vCPU | 74,40 (−57%) |
| SageMaker Serverless sumado (2 a 10 ms por invocación) | 2,5 a 12 |
| SageMaker de instancia, 2 × `ml.c5.xlarge` | ~298 |
| Demo en AWS (EP3) | 0,03 en total |

### 7.4 Estrategia de CI/CD

GitHub Actions (`.github/workflows/ci.yml`) en cada push y PR:

| Etapa | Qué hace |
|---|---|
| Test | ruff, 113 pruebas con Redis real, y reentrenamiento para comparar con el modelo versionado |
| Build | promtool valida Prometheus y las alertas; build de la imagen y prueba de humo |
| Deploy local | En `main`, construye la imagen del commit, verifica que sirva el modelo aprobado y la entrega como artefacto del run (7 días). `deploy/desplegar_local.sh` la baja con `gh`, la carga y levanta el sistema con ella |
| Deploy AWS (opcional) | Con `DEPLOY_AWS=true`, actualiza la EC2 al commit y verifica las URLs públicas; si la API no sirve el modelo aprobado, vuelve sola al commit anterior |

## 8. Conceptos transversales

### 8.1 Seguridad

| Medida | Qué protege | Verificación |
|---|---|---|
| TLS 1.3 (1.2 rechazado), HSTS, sin cabecera `Server` | Datos en tránsito | `scripts/verificar_seguridad.py` |
| `X-API-Key` en tiempo constante; cuota también para quien no se autentica | Acceso y fuerza bruta | CP-18 |
| Token bucket por cliente (200/s, ráfaga 400) | Abuso y denegación | 857 req/s → 26.357 respuestas 429, 0 errores |
| InputGuard con Luhn | Que no entre un número de tarjeta (PCI-DSS) | CP-01, CP-14 |
| Modelo verificado por SHA-256 | Cadena de suministro (AML.T0010) | CP-21 |
| Restricciones monotónicas | Evasión del modelo (AML.T0015) | CP-21 |
| Explicación solo para Fraud Ops | Extracción del modelo | Contrato de la API |
| Raíz de solo lectura, `no-new-privileges`, usuario sin privilegios | Ejecución de código en un contenedor | `docker-compose.yml`, Dockerfile |
| Secretos solo por variables de entorno; la API key se borra de los logs | Fuga de secretos | `logs_servicios.txt` |
| `/metrics` y `/v1/stats` solo en la red interna | Información de operación | 404 desde afuera |

### 8.2 Resiliencia

| Falla | Respuesta |
|---|---|
| Redis no responde | Decisión degradada a revisión, nunca aprobada (CP-19) |
| Falla la idempotencia | Se evalúa como nueva, sin 500 |
| RabbitMQ caído | El evento espera en un búfer de 10.000 |
| No hay modelo | Todo va a revisión |
| Se pasa de 60 ms | Responde degradado antes del corte de la pasarela |
| Un deploy deja la API sin el modelo aprobado | Vuelve sola al commit anterior |

### 8.3 Monitoreo y observabilidad

- **Métricas:** `/metrics` en formato Prometheus.
  - Solicitudes, decisiones por tipo, degradadas, 429, 401 y 422.
  - Histograma de latencia y eventos publicados y descartados.
  - Es la suma de los 2 workers de la tarea (CP-26).
- **Prometheus** lee la API y RabbitMQ cada 5 s y evalúa 6 alertas: API caída, p99 sobre 30 ms, más del 1% degradadas, eventos perdidos, shap-worker sin consumir y cola creciendo. Probado: al apagar el worker, la alerta se disparó a los 40 s.
- **Grafana:** tablero *SENTINEL-IA · Operación* (Figura 6).
- **Trazabilidad:**
  - cada decisión deja un evento en `decision.v1`, y cada caso, sus features y aportes;
  - el borde registra cada solicitud en JSON, sin la API key;
  - en AWS, todo va a CloudWatch.

![Figura 6. Grafana bajo carga de 116 tx/s: 111 req/s, p99 interno aproximado de 29 ms y 0,02% degradadas.](../evidencias/15_grafana.png)

## 9. Decisiones de arquitectura

Las D# son decisiones de la EP2 que el código cita; las N#, las que se tomaron al implementar (EP3 y EFT).

| # | Decisión | Alternativas | Por qué | Consecuencia |
|---|---|---|---|---|
| D1 | XGBoost en CPU | Red neuronal en GPU; regresión logística | Datos tabulares; < 1 ms; TreeSHAP exacto | Sin GPU; explicaciones exactas |
| D2 | Modelo en memoria de la API | Endpoint de SageMaker en la ruta del pago | Medido: 28 contra 660 ms de p99 y 21% degradadas; además, ~USD 298/mes para un endpoint sin arranque en frío | SageMaker para lotes, sombra y versiones nuevas; el cambio es una variable |
| N1 | Explicación asíncrona por eventos | SHAP en la respuesta | El pago no espera; no se expone el modelo | Hace falta un bus y un worker |
| N2 | Dos modelos: servicio (simulado) y benchmark (ULB) | Servir el modelo de la ULB | Las features PCA no se pueden calcular ni explicar en producción | Validación con fraude real sin renunciar a explicar |
| N3 | `compute_features` compartida | Código de features separado para entrenar | Evita la diferencia entre entrenamiento y servicio (RT2) | CP-20b la verifica |
| D10 | Reglas configurables fuera del código | Umbrales fijos | Cambiar la política sin desplegar | `PolicyRules`; en AWS, AppConfig |
| D15 | Kinesis en el diseño, RabbitMQ en la demo | Kafka | La pauta nombra RabbitMQ o Kafka | `publisher.py` aísla el transporte |
| N4 | Degradar antes que caer | Fallar cerrado | No cortar pagos; nunca aprobar a ciegas | Más revisión manual durante una falla |
| N5 | `/metrics` suma los workers | prometheus_client en modo multiproceso | Sin dependencias; Prometheus ve la tarea completa | Archivos en `/tmp` (memoria) |
| N6 | Demo local con Prometheus y Grafana | Demo en AWS | Reproducible y sin costo; AWS ya se midió en la EP3 | La CI puede volver a desplegar en AWS |

## 10. Requisitos de calidad

### 10.1 Árbol de calidad

| Atributo | Requisito | Prioridad |
|---|---|---|
| Rendimiento | p99 < 30 ms interno y < 100 ms en la pasarela, a 116 tx/s | Alta |
| Disponibilidad | Sin cortar pagos ante fallas de Redis, RabbitMQ o el modelo | Alta |
| Seguridad | Sin PAN; TLS 1.3; autenticación y cuota por cliente | Alta |
| Escalabilidad | Escalar horizontal por tareas; una zona caída sin violar el p99 | Media |
| Calidad del modelo | Menos falsos positivos que las reglas, recall ≥ 0,83 | Alta |
| Mantenibilidad | Cambiar modelo, store o bus sin tocar la API | Media |

### 10.2 Escenarios de calidad

| Escenario | Estímulo | Respuesta esperada | Resultado |
|---|---|---|---|
| Pico de pagos | 116 tx/s durante 3 min | p99 < 30 ms interno, 0% errores | 3,6 ms interno; 4,5 ms en el cliente |
| Redis cae | Timeout del store | Decisión degradada a revisión, sin 500 | CP-19 |
| Cliente abusivo | 857 req/s de una sola clave | 429 con `Retry-After`, servicio estable | 26.357 respuestas 429, 0 errores |
| Worker caído | Se detiene shap-worker | Pagos siguen; alerta | Alerta a los 40 s |
| Deploy defectuoso | Commit sin el modelo | Vuelve al commit anterior | Rollback probado el 9-12-2026 |
| Zona caída | 2 de 3 tareas, 0,5 vCPU | p99 < 30 ms | 24,2 ms |

### 10.3 Testing en diez pasos y resultados

El proceso completo, con la evidencia de cada paso, está en
[TESTEO_10_PASOS.md](../TESTEO_10_PASOS.md). En resumen:
- **Casos y pruebas:** 26 casos en 119 pruebas (113 unitarias y de integración, 6 de punta a punta), más 7 solicitudes de Postman.
- **Modelo, al umbral de rechazo:** precision 0,871, recall 0,831, F1 0,851, PR-AUC 0,918 y 0,09% de falsos positivos sobre legítimas.
- **Benchmark con fraude real (ULB):** precision 0,872 y recall 0,837.
- **Defectos:** las pruebas encontraron 8 que las unitarias no veían, y se corrigieron todos.

**Oportunidades de optimización:**
- tareas de 0,5 vCPU (−57% en la API);
- subir el objetivo de escalado de 40 a ~120 req/s por vCPU;
- cuota compartida en Redis o WAF;
- SHAP por lotes;
- revisar el umbral de rechazo con el costo de cada error.

## 11. Riesgos y deuda técnica

| Riesgo | Probabilidad e impacto | Mitigación |
|---|---|---|
| Un `id_tx` numérico de 13 a 19 dígitos pasa Luhn y se rechaza como tarjeta | ~10% de esos ids; pagos rechazados | El contrato con la pasarela fija identificadores no numéricos |
| El modelo se entrenó con datos simulados | Métricas optimistas en producción | Benchmark con la ULB; evaluación en sombra con SageMaker antes de cambiar de versión |
| Deriva de los datos (el fraude cambia) | Recall baja con el tiempo | Reentrenar en la CI con la misma partición temporal; métricas de decisiones en Grafana |
| Cliente sin `TCP_NODELAY` en la pasarela | +40 ms fijos por solicitud | Requisito en el contrato |
| La cuota es por proceso, no global | El límite real es 2 veces el configurado | Cuota en Redis o WAF |
| Región `us-east-1` en el laboratorio | Latencia de red desde Chile | Producción en `sa-east-1`, como el diseño |
| Credenciales de AWS Academy temporales | El deploy a AWS falla al vencer | Deploy a AWS opcional; deploy local con la imagen entregada por el CI |
| Una sola EC2 en la demo de AWS | Sin alta disponibilidad real | Diseño con 3 zonas medido en capacidad; ECS en producción |

## 12. Glosario

| Término | Significado en SENTINEL-IA |
|---|---|
| p50, p95, p99 | Latencia bajo la cual queda el 50, 95 o 99% de las solicitudes |
| Feature store | Redis con la historia de cada usuario: ventanas de 1 h y 24 h, perfil y dispositivos |
| Training-serving skew | Diferencia entre las features al entrenar y al servir; se evita con código compartido |
| Degradación controlada | Ante una falla, responder con menos información (y a revisión) en vez de caerse |
| Idempotencia | Repetir la misma solicitud da la misma decisión |
| TreeSHAP | Cálculo exacto del aporte de cada feature en modelos de árboles |
| PR-AUC | Área bajo la curva precision-recall; informativa con clases desbalanceadas |
| AIaaS | IA como servicio: aquí, SageMaker Serverless Inference |
| Arranque en frío | Latencia extra cuando la plataforma levanta capacidad nueva |

## Referencias

Amazon Web Services. (2026). *Amazon SageMaker AI pricing*. Recuperado el 27 de noviembre de 2026 de https://aws.amazon.com/sagemaker/ai/pricing/

Anthropic. (2026). *Claude* (Opus 5.5) [Modelo de lenguaje de gran escala]. https://claude.ai

Brown, S. (s. f.). *The C4 model for visualising software architecture*. https://c4model.com

Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. En *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining* (pp. 785-794). https://doi.org/10.1145/2939672.2939785

Dal Pozzolo, A., Caelen, O., Johnson, R. A., & Bontempi, G. (2015). Calibrating probability with undersampling for unbalanced classification. En *2015 IEEE Symposium Series on Computational Intelligence* (pp. 159-166). IEEE. https://doi.org/10.1109/SSCI.2015.33

Lundberg, S. M., Erion, G., Chen, H., DeGrave, A., Prutkin, J. M., Nair, B., Katz, R., Himmelfarb, J., Bansal, N., & Lee, S.-I. (2020). From local explanations to global understanding with explainable AI for trees. *Nature Machine Intelligence, 2*(1), 56-67. https://doi.org/10.1038/s42256-019-0138-9

Prometheus Authors. (s. f.). *Prometheus documentation*. https://prometheus.io/docs/

Rescorla, E. (2018). *The Transport Layer Security (TLS) protocol version 1.3* (RFC 8446). Internet Engineering Task Force. https://doi.org/10.17487/RFC8446

Saito, T., & Rehmsmeier, M. (2015). The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets. *PLOS ONE, 10*(3), e0118432. https://doi.org/10.1371/journal.pone.0118432

Sculley, D., Holt, G., Golovin, D., Davydov, E., Phillips, T., Ebner, D., Chaudhary, V., Young, M., Crespo, J.-F., & Dennison, D. (2015). Hidden technical debt in machine learning systems. En *Advances in Neural Information Processing Systems 28* (pp. 2503-2511).

Starke, G., & Hruschka, P. (s. f.). *arc42: Template for documentation of software and system architectures*. https://arc42.org

## Declaración de uso de IA generativa

Se utilizó Claude (Anthropic, 2026) para:
- implementar el simulador, el cálculo de features compartido, la autenticación, el borde TLS, las pruebas y la suma de métricas entre workers;
- configurar Prometheus, Grafana, las alertas y el deploy del CI;
- ejecutar y diagnosticar las pruebas de carga;
- preparar el despliegue en AWS Academy;
- dibujar los diagramas C4 a partir del código;
- redactar borradores de este documento, de la presentación y del guion de la defensa.

Las decisiones de diseño provienen de la EP1 y la EP2 del equipo. Las cifras
se midieron en el sistema y están respaldadas por los archivos de
`docs/evidencias/`. El equipo revisó y validó el contenido final.
