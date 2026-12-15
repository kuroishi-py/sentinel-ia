# Guion de la defensa · EFT ITY1102 · SENTINEL-IA

Presentación de apoyo: [EFT_Equipo7_SENTINEL-IA.pptx](EFT_Equipo7_SENTINEL-IA.pptx)
(y su [PDF](EFT_Equipo7_SENTINEL-IA.pdf), que GitHub muestra directo). Son 6
láminas para presentar y 6 de respaldo para las preguntas. La pauta sugiere
máximo 6 láminas. Postman: [SENTINEL-IA.postman_collection.json](SENTINEL-IA.postman_collection.json).

Las cifras salen de [RESULTADOS.md](../RESULTADOS.md) y del informe de la EP3.
Si se vuelve a medir, hay que actualizar las tres cosas.

## Formato de la defensa

| Parte | Tiempo | Quién | Indicadores |
|---|---|---|---|
| Presentación grupal con demo en vivo | 10 min | Todos, una lámina cada uno o más | IE3, IE5, IE10, IE12, IE14, IE16, IE18, IE20, IE22, IE25 |
| Preguntas individuales | ~3 min por persona | Cada uno | IE26 (dominio del proyecto), IE27 (aporte propio) |

La pauta pide dos cosas para esta parte:
- **Cada integrante presenta al menos una sección técnica que haya implementado.**
- **Todos participan en la demo.**

Las preguntas individuales cubren cuatro temas: decisiones arquitectónicas,
componentes implementados, pruebas realizadas y medidas de seguridad. La
sección 5 tiene respuestas para cada uno.

### Reparto

Cada integrante tiene un issue con su parte, las preguntas que le pueden tocar y
su lista de tareas. Ahí confirma o propone un cambio.

| Integrante | Láminas | En la demo (lámina 5) | Respaldo | Tiempo | Issue |
|---|---|---|---|---|---|
| Pavón | 1 y 6 | Paso 2, toma de cuenta | 10 | 2:50 | [#15](https://github.com/kuroishi-py/sentinel-ia/issues/15) |
| Peña y Lillo | 2 | Paso 3, prueba de tarjeta | 8 y 9 | 2:30 | [#16](https://github.com/kuroishi-py/sentinel-ia/issues/16) |
| Farenden | 4 | Paso 4, seguridad en Postman | 11 | 2:10 | [#17](https://github.com/kuroishi-py/sentinel-ia/issues/17) |
| Martínez | 3 | Pasos 1 y 5, cierre y teclado | 12 | 2:30 | [#18](https://github.com/kuroishi-py/sentinel-ia/issues/18) |

En el orden de la presentación:

| Lámina | Tiempo | Presenta |
|---|---|---|
| 1. Caso y objetivos | 1:00 | Pavón |
| 2. Arquitectura C4 | 2:00 | Peña y Lillo |
| 3. Decisiones y alternativas | 1:30 | Martínez |
| 4. Patrones y principios | 1:30 | Farenden |
| 5. Demo en vivo | 3:00 | Martínez, Pavón, Peña y Lillo, Farenden y Martínez, en ese orden |
| 6. Resultados y costos | 1:00 | Pavón |

**Por confirmar:** la pauta exige que cada uno presente algo que haya
**implementado**, y lo pregunta IE27. Lo de Farenden y Peña y Lillo no queda
registrado en los commits. Si implementaron otra pieza, lo dicen en su issue y
se cambia la lámina.

---

## 1. Antes de presentar (la noche anterior y 30 min antes)

**La demo es local.** Todo corre con `docker compose` en el PC del equipo. AWS
(EC2 y SageMaker, medido el 27-11-2026 en la EP3) se muestra con sus capturas,
08 a 14 de `docs/evidencias/`.

1. `git pull` y levantar con la imagen que el CI probó y entregó para ese
   commit: `bash deploy/desplegar_local.sh` desde Git Bash (o `make
   desplegar-local`). Termina cuando la API sirve el modelo aprobado. Si la
   imagen no se puede bajar: `docker compose up -d --build`.
2. `docker compose ps`: 8 servicios, todos `healthy` salvo proxy y worker, que
   no tienen health check.
3. Si el proyector no es el PC con Docker: `make demo` y abrir la URL
   `trycloudflare.com` que imprime.
4. Apagar lo que no sea de la demo y cerrar programas pesados. El 9-12-2026, con
   la red de Docker cargada, la latencia de k6 subió de 5 a cientos de ms. Si
   el docente pregunta por rendimiento, mostrar las cifras medidas (lámina 6) y
   no una carga en vivo.

**Pestañas del navegador, en este orden**
1. Consola, toma de cuenta: <https://localhost:8444/?vista=probar&escenario=ato>
2. Consola, prueba de tarjeta: <https://localhost:8444/?vista=probar&escenario=tarjeta>
3. Consola, calidad del modelo: <https://localhost:8444/?vista=modelo>
4. Swagger: <https://localhost:8443/docs>
5. RabbitMQ: <http://localhost:15672>, guest/guest
6. Grafana: <http://localhost:3000> (abre sin login en el tablero *SENTINEL-IA · Operación*)
7. Prometheus, alertas: <http://localhost:9090/alerts>
8. GitHub Actions: la última corrida de *ci* en `main`, con test, build y la imagen entregada
9. Capturas de AWS de la EP3 (`docs/evidencias/08` a `14`): SageMaker, CloudWatch y EC2

Para que Grafana muestre curvas y no ceros, deja corriendo una carga suave
durante la presentación:
`docker compose exec api python -m src.demo.seed --users 20000` y después
`DURACION=20m TASA=20 docker compose --profile carga run --rm k6`.

**Postman**
1. Importar `SENTINEL-IA.postman_collection.json` y precargar los usuarios:
   `docker compose exec api python -m src.demo.seed --users 20000`. La compra
   normal (solicitud 4) usa uno de ellos, con su celular y su monto de siempre, y
   se aprueba. Probado tres veces el 9-12-2026: APPROVE con score 0,00.
2. La variable `base` ya apunta a `https://localhost:8443`.
3. En local, desactivar *SSL certificate verification* en Settings: el certificado lo firma la CA local de Caddy.
4. Correr la colección completa una vez con el Runner: las 7 pruebas deben pasar.
   Correrla también **calienta el sistema**. La primera decisión después de
   levantarlo puede salir `REVIEW` con `DEGRADED_TO_REVIEW`: abrir las
   conexiones excede el presupuesto de 60 ms. Es el diseño (nunca aprobar a
   ciegas), pero mejor que no sea la primera que vea el docente.

Probado el 9-12-2026 contra el borde TLS local: las 7 solicitudes responden lo
esperado (200, 401, 401, 200, 200 con `X-Idempotent-Replay: true`, 422 y 404).

**Credenciales:** la API key de la demo local es `sentinel-demo-local` y está en
el repositorio, a propósito: es solo para la demo. Si se define una propia en
`.env` (que no se versiona), llevarla en un gestor de contraseñas, no en un
papel.

**Respaldo en la nube:** subir el PPT y el PDF a Drive u OneDrive. La pauta lo pide.

---

## 2. Guion por lámina

### Lámina 1 · Caso y objetivos (1:00) · IE3

**Presenta:** Pavón

**Decir:**
> SENTINEL-IA es el sistema de detección de fraude de una fintech de pagos que procesa un millón de transacciones al día, con picos de 116 por segundo. La pasarela nos da 100 milisegundos para decidir si un pago se aprueba, se revisa o se rechaza. Hoy esa decisión la toma un motor de reglas que marca un 40% de falsos positivos: bloquea a clientes legítimos y satura a los analistas.
>
> Nos pusimos cuatro objetivos, y a la derecha está lo que medimos en cada uno. El p99 en el pico es de 4,5 ms, con una meta de 100. Donde el motor de reglas da 6.396 alertas falsas, el modelo da 63. Una vCPU sostiene 375 solicitudes por segundo, y habíamos supuesto 120. Y cada revisión llega al analista con la explicación exacta de por qué.

**Coherencia con el negocio:** el negocio quiere menos fricción para el cliente
legítimo sin dejar pasar más fraude. Cada objetivo técnico responde a eso: la
latencia, para no cortar pagos; los falsos positivos, para no bloquear clientes;
la explicación, para que el analista decida rápido.

### Lámina 2 · Arquitectura C4 (2:00) · IE10, IE9

**Presenta:** Peña y Lillo

**Decir:**
> Esta es la arquitectura en tres niveles de C4. El nivel 4, el de código, está en el respaldo.
>
> **Contexto:** la pasarela de pagos llama a SENTINEL-IA por HTTPS y recibe una decisión. El analista de Fraud Ops trabaja en la consola. SageMaker aparece punteado porque lo usamos para lotes y evaluación en sombra, no en la ruta del pago. En la lámina siguiente explicamos por qué.
>
> **Contenedores:** el borde Caddy termina TLS 1.3 y le pasa la solicitud a decision-api, que tiene el modelo XGBoost en memoria y lee la historia del usuario en Redis. Hasta ahí llega el camino síncrono, el que espera la pasarela. La decisión se publica en RabbitMQ, el shap-worker calcula la explicación y crea el caso que ve el analista. Ese camino es asíncrono: el pago nunca lo espera.
>
> **Componentes de decision-api:** son ocho pasos en este orden. Primero lo que rechaza barato: autenticación, cuota y el guard que impide que entre un número de tarjeta. Después lo caro: features, modelo y política. La publicación del evento va al final, fuera de la ruta del pago.

**Planificación de capacidad (lo que más pregunta IE10):**
> El diseño de la EP2 supuso 120 solicitudes por segundo por vCPU. Lo medimos: una vCPU sostiene 375 con p99 de 25 ms. El pico de 116 cabe en 3 tareas, una por zona de disponibilidad, con margen de 9 veces. Incluso con media vCPU por tarea y una zona caída, el p99 es de 24,2 ms. Por eso el diseño y la capacidad son coherentes: el mínimo de tres tareas lo fija la alta disponibilidad, no la carga.

### Lámina 3 · Decisiones y alternativas (1:30) · IE12, IE5, IE14

**Presenta:** Martínez

**Decir:**
> Las seis decisiones de la tabla tienen una alternativa que consideramos y el dato que la descartó. Me detengo en la más importante, la D2: dónde corre el modelo.
>
> La pauta pide SageMaker, así que desplegamos el mismo modelo, verificado por SHA-256, en un endpoint Serverless. Después medimos los dos caminos en AWS con la misma carga de 116 tx/s, cambiando una sola variable. Con el modelo en memoria, el p99 fue de 28 ms. Con el endpoint, de 660 ms, y el 21% de los pagos quedó degradado a revisión. El modelo tarda 2 ms; el resto es red y arranque en frío.
>
> En infraestructura, usamos CPU y no GPU porque XGBoost sobre datos tabulares predice en menos de un milisegundo. Y en el laboratorio usamos EC2 con docker compose en vez de ECS Fargate, porque AWS Academy no permite la red de producción. Son las mismas imágenes y las mismas interfaces, así que se migra sin tocar código.

**Cierre de la lámina:** cambiar dónde corre el modelo es una variable de
entorno, `SCORER_BACKEND`. Esa flexibilidad estaba en el diseño.

### Lámina 4 · Patrones y principios (1:30) · IE12, IE3, IE16

**Presenta:** Farenden

**Decir:**
> Cada patrón aporta a la escalabilidad, a la tolerancia a fallos o a la seguridad, según los colores. Destaco tres.
>
> **Pub/Sub:** la explicación viaja por un evento. Durante la carga se publicaron y consumieron 116 mensajes por segundo, sin perder ninguno.
>
> **Degradación controlada:** si Redis no responde, la decisión sale degradada y va a revisión. Nunca se aprueba a ciegas. Esto lo encontró una prueba de carga: antes, un Redis lento devolvía error 500.
>
> **Token bucket por cliente:** un solo cliente ofreció 857 solicitudes por segundo; recibió 26.357 respuestas 429 y el servicio no tuvo ningún error.
>
> A la derecha está el grado de cumplimiento de cada principio, cada uno con su evidencia. En observabilidad, Prometheus lee la API y RabbitMQ cada 5 segundos, Grafana lo grafica y hay seis alertas. Las probamos: al apagar el shap-worker, la alerta se disparó a los 40 segundos.

### Lámina 5 · Demo en vivo (3:00) · IE20, IE18, IE22, IE16

Los cuatro narran. Martínez maneja el teclado de principio a fin. La lámina
muestra cuatro pasos porque junta la toma de cuenta y la prueba de tarjeta (2 y 3
de esta lista); el nombre de quien narra está en cada uno.

1. **Sistema arriba (20 s) · Martínez.** En la terminal, `docker compose ps`: los 8
   servicios. *"Es la imagen que el CI probó y entregó para este commit; la
   consola y la API entran por un borde con TLS 1.3."* Si preguntan por AWS:
   *"En la EP3 lo desplegamos en EC2 con SageMaker y lo medimos; están las
   capturas, y el CI puede volver a desplegarlo."*
2. **Toma de cuenta (50 s) · Pavón.** Pestaña 1. *"Le armamos a un usuario un mes de
   compras normales en Chile. Ahora alguien entra desde un dispositivo nuevo en
   Argentina y compra en un comercio riesgoso."* Señalar la tabla: REJECT en
   2 a 3 ms. Esperar la explicación: *"La explicación llegó por RabbitMQ: compra en
   el extranjero, dispositivo nuevo, comercio con 9,6% de fraude histórico. La
   antigüedad del usuario empujaba en contra."*
3. **Prueba de tarjeta (30 s) · Peña y Lillo.** Pestaña 2. *"Son compras de unos mil pesos en
   comercios distintos, cada dos minutos. Las primeras pasan; cuando se
   acumulan en la última hora, se rechazan. Lo que la delata es la velocidad,
   no el monto."* El punto de quiebre depende de la hora, porque la hora del día
   es una feature. El 9-12-2026 a las 19:25 pasaron las tres primeras y se
   rechazaron todas desde la cuarta; en la captura del informe fue desde la
   tercera. No prometer un número exacto.
4. **Seguridad en Postman (40 s) · Farenden.** Solicitud 2: 401 sin clave. Solicitud 4:
   decisión, score y latencia. Solicitud 6: un número de tarjeta en un campo
   devuelve 422. *"La respuesta a la pasarela no trae la explicación: eso
   facilitaría extraer el modelo."*
5. **Monitoreo (40 s) · Martínez.** En Grafana: solicitudes por segundo, p99 contra la
   línea de 30 ms, decisiones por tipo y el bus de eventos, con lo publicado por
   la API y lo entregado al worker parejos. *"Prometheus lee las métricas por la
   red interna; desde afuera no existen."* Lo muestra la solicitud 7 de Postman:
   `/metrics` da 404. Si sobra tiempo, el log JSON del borde: `docker compose logs --tail 5 proxy` (sin la API key).
   Opcional, si el docente pregunta por las alertas: `docker compose stop
   worker`. A los ~40 s, *Alertas activas* pasa a 1 (`ExplicacionesSinConsumidor`).
   Después, `docker compose start worker`.

**Cierre de la demo (Martínez):**
> La pasarela recibe solo la decisión. El analista recibe el caso con el motivo en su idioma.

### Lámina 6 · Resultados y costos (1:00) · IE25, IE22, IE20

**Presenta:** Pavón

**Decir:**
> Cuatro números. El p99 es de 4,5 ms en local y 28 ms en AWS, con una meta de 100. Al rechazo, el modelo tiene precision 0,87 y recall 0,83, medidos en 14 días que nunca vio: la partición es temporal. Hay 119 pruebas en 26 casos, y el CI las corre con un Redis real en cada cambio. Y la capacidad medida baja el costo de la API en un 57%.
>
> El gráfico resume la elección de la plataforma AIaaS. SageMaker Serverless es barato, entre 2,5 y 12 dólares al mes a un millón de transacciones diarias, pero dejó el 21% de los pagos en revisión. Un endpoint de instancia evita el arranque en frío, pero cuesta unos 298 dólares al mes, cuatro veces la API completa, para un modelo que tarda 2 ms. Por eso SageMaker queda para lotes, evaluación en sombra y prueba de versiones nuevas.
>
> En impacto: cien veces menos alertas falsas, el 99,4% de los pagos pasa sin fricción, y el sistema completo cuesta el 4,8% del fraude anual que busca contener.

---

## 3. Si algo falla en la demo

| Falla | Qué hacer |
|---|---|
| No baja la imagen del CI (`gh` sin sesión o artefacto vencido a los 7 días) | `docker compose up -d --build` construye la misma imagen en el PC |
| Un servicio no queda `healthy` | `docker compose logs <servicio>`; `docker compose up -d` lo vuelve a levantar |
| La consola no carga | `docker compose restart dashboard`; mientras, mostrar Swagger o Postman |
| Grafana en cero o sin datos | Falta tráfico: correr k6 con una tasa baja (sección 1). Si no carga: `docker compose restart grafana`, y mostrar la captura 15 |
| La explicación no aparece | `docker compose logs worker`; mostrar la pestaña de casos con casos anteriores |
| Postman rechaza el certificado | Settings → desactivar *SSL certificate verification* |
| Sin internet | Todo lo local funciona sin internet, salvo los túneles de `make demo` y bajar la imagen |

---

## 4. Versión de 5 minutos

La pauta da 5 minutos en un apartado y 10 en otro. Si el docente pide 5:
- Lámina 1: 30 s
- Lámina 2: 1 min, solo contenedores y capacidad
- Lámina 3: 45 s, solo D2
- Lámina 4: se salta; los patrones se nombran en la demo
- Lámina 5: 2 min, pasos 2, 4 y 5
- Lámina 6: 45 s

---

## 5. Preguntas individuales

Las respuestas de [DEFENSA.md](../DEFENSA.md) §4 siguen vigentes: modelo,
datos, SageMaker, costos, seguridad y pruebas. Aquí van las que agrega la EFT,
ordenadas por los cuatro temas que anuncia la pauta.

### Decisiones arquitectónicas

**¿Qué hay en cada nivel de C4 y por qué ese corte?**
Contexto: la pasarela, el analista y SageMaker como sistema externo.
Contenedores: lo que se despliega por separado (borde, API, Redis, RabbitMQ,
worker y consola). Componentes: los ocho pasos de decision-api. Código: los
`Protocol` de `scorer.py` y `features.py`. El corte sigue lo que escala y
falla por separado.

**¿Cómo se relaciona la planificación de capacidad con la arquitectura?**
Separar la explicación del pago hace que la API solo cargue con el trabajo
barato: medimos 375 req/s por vCPU. Por eso el mínimo de 3 tareas lo fija la
alta disponibilidad (una por zona) y no la carga. Con una zona caída, 2 tareas
de 0,5 vCPU siguen bajo 30 ms de p99.

**¿Por qué microservicios y no un monolito?**
La API tiene un SLA de milisegundos; el SHAP es más caro y no tiene apuro. Si
corrieran en el mismo proceso, un pico de revisiones subiría la latencia de
todos los pagos. Separados, cada uno escala con su propia métrica.

**¿Cómo monitorean el sistema?**
- Prometheus lee cada 5 s `/metrics` de la API y las métricas de RabbitMQ, por la red interna.
- Grafana tiene un tablero con latencia p50/p95/p99, decisiones por tipo, rechazos en la puerta, bus de eventos y alertas.
- Las seis alertas son: API caída, p99 sobre 30 ms, más del 1% degradadas, eventos perdidos, worker sin consumir y cola creciendo.
- En AWS, además, CloudWatch con los logs de cada contenedor.

**¿Qué problema tuvieron al conectar Prometheus?**
La API corre con 2 workers de gunicorn y cada uno lleva sus contadores. Prometheus
recibía la respuesta de uno al azar, así que los contadores saltaban. Ahora cada
worker deja sus contadores en `/tmp` cada segundo y `/metrics` responde la suma.
Lo verificamos: 300 solicitudes enviadas, 300 contadas, aunque las atendieron
los dos workers. Cuesta menos del 0,05% de una CPU.

**¿Qué principio cumplen menos?**
Ahora, la alta disponibilidad real: en el laboratorio es una sola EC2. El diseño
reparte 3 tareas en 3 zonas, y medimos que una zona caída sigue bajo 30 ms, pero
eso no se desplegó en AWS Academy.

**¿Cómo es el CI/CD?**
GitHub Actions, en tres etapas. Para la demo local, el deploy es la imagen
que el CI entrega como artefacto del commit, que `deploy/desplegar_local.sh` baja y
levanta verificando el modelo. Hacia AWS:
- **Test**, en cada push y PR: ruff, 113 pruebas con Redis real y el control
  de que el modelo versionado sea el que sale del entrenamiento.
- **Build:** valida la configuración de Prometheus con promtool, construye la
  imagen y la levanta con una prueba de humo.
- **Deploy**, solo en `main` y con las dos anteriores en verde: abre el puerto
  22 solo para el runner y actualiza la EC2 al commit exacto. Verifica desde
  Internet que la API sirva el modelo aprobado, que pida API key y que
  `/metrics` no se vea. Al final vuelve a cerrar el puerto.

Si la API no queda sirviendo el modelo aprobado, el deploy vuelve solo al
commit anterior. Lo probamos con un commit roto a propósito, el modelo
inexistente. Un detalle que encontramos: sin modelo, la API se declara lista
igual (manda todo a revisión, que es su degradación), así que la verificación
compara la versión del modelo y no solo el health check.

**¿Por qué el deploy no corre siempre?**
Las credenciales de AWS Academy vencen al cerrar el laboratorio. El deploy
automático se activa con la variable `DEPLOY_AWS=true` cuando el laboratorio
está encendido, y también se puede lanzar a mano desde Actions.

### Componentes implementados

Cada integrante prepara **su** respuesta con tres datos:
1. qué archivo o pieza hizo;
2. qué decisión tomó;
3. qué número lo respalda.

Por ejemplo, el benchmark ULB: `src/training/download_dataset.py` y el
entrenamiento sobre 284.807 transacciones reales, con precision 0,872 y recall
0,837 al umbral 0,80.

### Pruebas realizadas

**¿Qué tipos de prueba hay?**
- **Unitarias:** guardrails, política, cuota, features y modelo.
- **De integración:** la API con Redis real y paridad entre Redis y memoria.
- **De punta a punta (CP-23):** recorren TLS, API, Redis, RabbitMQ y worker hasta el caso.
- **De carga:** k6 y Locust a 116 tx/s.
- **De seguridad:** `scripts/verificar_seguridad.py`.

Son 26 casos en 119 funciones. La lámina 10 del respaldo tiene la tabla. CP-26
verifica que `/metrics` sume bien los workers y que Grafana y las alertas
consulten series que existen.

**¿Qué optimizaron gracias a las pruebas?**
- Un hilo de XGBoost por proceso: p99 interno de 62 a 3,5 ms.
- El 500 con Redis lento pasó a ser una degradación.
- La capacidad medida permite tareas de 0,5 vCPU: un 57% menos de costo en la API.

### Medidas de seguridad

**¿Qué protege los datos en tránsito?**
TLS 1.3 en el borde, con TLS 1.2 rechazado, y HSTS. Entre contenedores, la
red interna de Docker; en producción, mTLS en el ALB.

**¿Qué impide que entre un número de tarjeta?**
InputGuard aplica Luhn a todos los campos de texto y responde 422.

**¿Cómo se autentica la pasarela?**
Con `X-API-Key`, comparada en tiempo constante, y una cuota por cliente
autenticado. Quien no se autentica también tiene cuota, así que probar claves
tiene un límite.

**¿Qué más se cuidó?**
- Contenedores con raíz de solo lectura y `no-new-privileges`.
- Secretos solo en variables de entorno.
- El log del borde borra la API key.
- El modelo se verifica por SHA-256.
- Restricciones monotónicas contra la evasión.

---

## 6. Aporte individual (IE27)

Cada uno escribe aquí su aporte en dos o tres frases, con un archivo y un
número, y lo ensaya en voz alta.

| Integrante | Qué implementó | Archivo o evidencia | Número que lo respalda |
|---|---|---|---|
| Martínez | | | |
| Farenden | | | |
| Peña y Lillo | | | |
| Pavón | | | |

---

## 7. Estado de lo que pide la EFT

Hay que saberlo antes de que lo pregunten.

| Pide la EFT | Estado | Qué falta |
|---|---|---|
| Monitoreo con Prometheus y Grafana | Hecho | `deploy/monitoreo/`: Prometheus, 6 alertas y tablero de Grafana; probado el 9-12-2026 (captura 15) |
| CI/CD con build, test y deploy | Hecho | Deploy local: el CI entrega la imagen probada de cada commit como artefacto y `deploy/desplegar_local.sh` la levanta. El deploy a AWS, con rollback automático, queda opcional ([DESPLIEGUE_AWS.md §8](../DESPLIEGUE_AWS.md#8-despliegue-continuo-desde-github-actions)) |
| C4 en los cuatro niveles, en el informe | Hecho | `docs/diagramas/c4_*.png`, en el arc42 §3 y §5 y en las láminas 2 y 9 |
| Documentación arc42 completa | Hecho | [SENTINEL-IA_arc42.md](../arc42/SENTINEL-IA_arc42.md) y su PDF: las 12 secciones, con el mapa a los apartados 1.1 a 1.9 de la pauta. Faltan los `[COMPLETAR]` de docente, fecha y retroalimentación |
| Proceso de testeo en diez pasos (8 de 10 en el video) | Hecho | [TESTEO_10_PASOS.md](../TESTEO_10_PASOS.md). Contrastar los nombres de los pasos con la guía del curso |
| Video de 5 a 8 minutos | Hecho | [docs/video/](../video/README.md): 5:45, grabado sobre el sistema local con subtítulos y sin voz. Si el equipo lo quiere narrar, el índice de escenas sirve de guion |
| Retroalimentación del docente de la EP2 | Pendiente (equipo) | Issue #12; escribirla en el arc42, al inicio |
