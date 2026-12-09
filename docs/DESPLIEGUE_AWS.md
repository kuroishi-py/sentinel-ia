# Despliegue en AWS · EP3

Cómo se lleva SENTINEL-IA a AWS Academy (Learner Lab) para cubrir lo que la
pauta pide en la nube: el modelo en un endpoint de SageMaker, el sistema con
URLs públicas, y logs y métricas en CloudWatch. Todo se ejecuta desde la
**terminal del Learner Lab** (o AWS CloudShell), que ya trae las credenciales,
sin instalar nada en el computador.

| Pieza | Qué queda | Punto de la pauta |
|---|---|---|
| Endpoint de SageMaker | Serverless Inference con el mismo modelo versionado de la API | 1.1, 1.2 |
| Instancia EC2 | `docker compose` completo detrás de Caddy, con certificado público | 1.2, 1.3 |
| CloudWatch | Grupos `/sentinel-ia/*` y métricas del endpoint y de la instancia | 1.2 |

## Decisiones

- **No se reentrena en AWS.** Se publica el mismo `artifacts/model.json` que
  sirve la API, verificado por SHA-256. Así los dos backends de `scorer.py`
  son el mismo modelo y la comparación de latencia mide solo dónde corre
  (decisión D2 de la EP2). `src/training/sagemaker_deploy.py` lo comprueba:
  manda al endpoint las transacciones de `artifacts/sagemaker_parity.json` y
  compara con el score de la API.
- **Región `us-east-1`.** Learner Lab no habilita `sa-east-1`. Es una
  desviación del diseño: con la pasarela en Santiago se sumaría la latencia
  de red hasta Virginia. Por eso los resultados separan la latencia interna
  (`latency_ms`, `/v1/stats`) de la que mide el cliente.
- **EC2 en vez de ECS Fargate.** La red de producción de la EP2 (PrivateLink,
  NLB, ALB con mTLS) no cabe en Learner Lab. Una instancia con el mismo
  `docker compose` mantiene las interfaces; Caddy hace de ALB con TLS 1.3 y
  certificados de Let's Encrypt sobre `sslip.io`.

## Pasos

### 1. Abrir la terminal

Learner Lab → *Start Lab*. La terminal está en la misma página (trae Python 3.7
y la CLI de AWS con las credenciales del laboratorio). También sirve CloudShell
desde la consola, en `us-east-1`.

### 2. Traer el repositorio

```bash
git clone https://github.com/kuroishi-py/sentinel-ia.git
cd sentinel-ia
```

### 3. Endpoint de SageMaker

```bash
python3 src/training/sagemaker_deploy.py --region us-east-1
```

Solo necesita `boto3`: replica lo que hace el SDK de SageMaker para un
`XGBoostModel` (código en S3 y variables `SAGEMAKER_*`), porque el SDK no se
instala bien en el Python 3.7 de la terminal del laboratorio.

Toma de 3 a 8 minutos. Termina con la tabla de paridad (score de la API frente
al del endpoint, que deben coincidir) y el nombre del endpoint. Si Learner Lab
no permite endpoints serverless, usar uno de instancia:
`--instance-type ml.m5.large`.

### 4. Instancia EC2

```bash
bash deploy/aws_ec2.sh
```

Crea el grupo de seguridad (80 y 443 abiertos, 22 solo para CloudShell), la
llave SSH, una IP elástica y la instancia `t3.medium`. La instancia se
configura sola en unos 10 minutos con `deploy/ec2_user_data.sh`. Las URLs, el
usuario y la contraseña del dashboard y la API key quedan en
`~/sentinel-ia-credenciales.txt` (solo en CloudShell, nunca en el repositorio).

Avance:

```bash
ssh -i ~/.ssh/sentinel-ia.pem ec2-user@<ip> 'tail -n 20 /var/log/sentinel-ia.log; cat /var/log/sentinel-ia-ready'
```

### 5. Verificar

```bash
API=https://api.<ip-con-guiones>.sslip.io
KEY=<api key>
curl -s $API/health/ready
curl -s -o /dev/null -w "%{http_code}\n" -X POST $API/v1/score -d '{}'     # 401 sin clave
```

Swagger en `$API/docs` (botón *Authorize*) y la consola en
`https://dashboard.<ip-con-guiones>.sslip.io`. Grafana queda en
`https://grafana.<ip-con-guiones>.sslip.io`, con el mismo usuario y contraseña
de la consola; Prometheus no se publica, Grafana lo lee por la red interna.
Una instancia creada antes de agregar Grafana no tiene `GRAFANA_HOST` en su
`.env`: hay que agregarlo (y `GRAFANA_ADMIN_PASSWORD`) o volver a desplegar.

### 6. Prueba de carga desde CloudShell

```bash
curl -fsSL https://github.com/grafana/k6/releases/download/v0.55.0/k6-v0.55.0-linux-amd64.tar.gz | tar -xz
mkdir -p reports
API_URL=$API SENTINEL_API_KEY=$KEY DURACION=2m ./k6-v0.55.0-linux-amd64/k6 run load/k6_pico.js
```

Después, el mismo sistema con el modelo en SageMaker:

```bash
ssh -i ~/.ssh/sentinel-ia.pem ec2-user@<ip> "cd /opt/sentinel-ia && \
  sed -i 's/^SCORER_BACKEND=.*/SCORER_BACKEND=sagemaker/; s/^SAGEMAKER_ENDPOINT=.*/SAGEMAKER_ENDPOINT=<endpoint>/' .env && \
  docker compose -f docker-compose.yml -f deploy/docker-compose.aws.yml up -d api"
curl -s $API/health/ready        # "backend": "sagemaker"
```

y se repite k6. El endpoint serverless tiene arranque en frío: conviene enviar
unas 20 transacciones antes de medir y anotar el arranque como hallazgo.

### 7. Evidencias

| Evidencia | Dónde |
|---|---|
| Endpoint `InService` y su configuración | SageMaker → Inference → Endpoints |
| Invocaciones y latencia del endpoint | CloudWatch → Métricas → SageMaker: `Invocations`, `ModelLatency`, `OverheadLatency` |
| Logs de cada servicio | CloudWatch → Grupos de registros → `/sentinel-ia/*` |
| CPU de la instancia durante la carga | EC2 → la instancia → Monitoreo |
| Swagger y dashboard públicos | Las URLs del paso 5 |

### 8. Despliegue continuo desde GitHub Actions

Con la instancia creada (paso 4), cada push a `main` puede desplegarse solo.
El job `deploy-aws` de `.github/workflows/ci.yml` corre después de que pasan
las pruebas y la construcción de la imagen:

1. Comprueba que las credenciales del laboratorio sigan vigentes.
2. Busca la instancia encendida con la etiqueta `Name=sentinel-ia` y su grupo de seguridad.
3. Abre el puerto 22 solo para la IP del runner de GitHub. El paso final lo
   vuelve a cerrar, también si algo falla.
4. Por SSH corre `deploy/actualizar_ec2.sh <commit>` en la instancia, que:
   - deja el repositorio en ese commit;
   - completa el `.env` si falta algo nuevo (por ejemplo `GRAFANA_HOST`);
   - levanta lo que cambió con `docker compose up --build`;
   - espera a que la API sirva la versión del modelo aprobado en ese commit
     (`artifacts/metadata.json`).

   Si en 3 minutos no lo logra, vuelve al commit anterior y el job queda en rojo.
5. Verifica desde Internet: la versión del modelo en `/health/ready`, 401 sin
   API key, 404 en `/metrics` y la consola y Grafana pidiendo contraseña.

**Configurarlo, una vez por cuenta.** En GitHub → Settings → Secrets and
variables → Actions:

| Tipo | Nombre | Valor |
|---|---|---|
| Secret | `EC2_SSH_KEY` | El contenido de `~/.ssh/sentinel-ia.pem` de CloudShell (`cat ~/.ssh/sentinel-ia.pem`) |
| Secret | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN` | Learner Lab → *AWS Details* → *Show* en AWS CLI |
| Variable | `DEPLOY_AWS` | `true` para desplegar en cada push a `main` |
| Variable | `AWS_REGION` | Opcional; por omisión `us-east-1` |

Las credenciales de Learner Lab **vencen al cerrar la sesión** (unas 4 horas).
Hay que copiarlas de nuevo cada vez que se inicia el laboratorio, o el job
falla con un mensaje que lo dice. Desde un equipo con `gh` autenticado y el
repositorio clonado, cada comando pide el valor; se pega el de *AWS Details*:

```bash
gh secret set AWS_ACCESS_KEY_ID
gh secret set AWS_SECRET_ACCESS_KEY
gh secret set AWS_SESSION_TOKEN
gh secret set EC2_SSH_KEY < sentinel-ia.pem     # una vez: la llave bajada de CloudShell
gh variable set DEPLOY_AWS --body true
```

Sin `DEPLOY_AWS=true`, los push no despliegan y la CI no queda en rojo cuando
el laboratorio está apagado. Para desplegar a mano: Actions → *ci* → *Run
workflow* en `main`. GitHub registra cada despliegue en el entorno
`aws-academy`, con el enlace a la consola.

Probado el 9-12-2026 con la instancia simulada en Docker (sin AWS):
- **Despliegue normal:** de `2ffbece` a `ade2681`; agregó `GRAFANA_HOST` al `.env` y dejó los 8 contenedores sanos.
- **Commit roto a propósito** (modelo inexistente): no pasó la verificación y la instancia volvió sola a `ade2681`, que siguió sirviendo `v1.0.0-sim`.

### 9. Limpieza

Learner Lab detiene la instancia al cerrar la sesión y la vuelve a encender al
iniciarla; con la IP elástica, las URLs no cambian. Al terminar la evaluación:

```bash
python3 src/training/sagemaker_deploy.py --region us-east-1 --delete <endpoint>
aws ec2 terminate-instances --instance-ids <instancia>
aws ec2 release-address --allocation-id <eipalloc-...>    # después de terminar la instancia
```
