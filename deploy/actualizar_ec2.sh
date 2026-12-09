#!/bin/bash
# Actualiza la instancia EC2 de SENTINEL-IA a un commit y verifica que quede lista.
#
# Lo corre el job deploy-aws de la CI (.github/workflows/ci.yml) por SSH:
#
#   ssh ec2-user@<ip> "bash -s -- <sha>" < deploy/actualizar_ec2.sh
#
# Tambien sirve a mano, desde la instancia: bash deploy/actualizar_ec2.sh <sha>
#
# 1. deja el repositorio en el commit pedido;
# 2. completa el .env si le falta algo que agrego una version nueva (GRAFANA_HOST);
# 3. reconstruye y levanta solo lo que cambio (docker compose up --build);
# 4. espera /health/ready con el modelo cargado;
# 5. si no queda lista en 3 minutos, vuelve al commit anterior y falla.
#
# Variables opcionales: APP (/opt/sentinel-ia), COMPOSE_FILES (los de AWS).

set -euo pipefail

SHA=${1:?Uso: actualizar_ec2.sh <sha>}
APP=${APP:-/opt/sentinel-ia}
COMPOSE_FILES=${COMPOSE_FILES:-"-f docker-compose.yml -f deploy/docker-compose.aws.yml"}
ESPERA_S=${ESPERA_S:-180}

say() { printf '\n== %s\n' "$*"; }
# shellcheck disable=SC2086 # COMPOSE_FILES son varias opciones a proposito
compose() { docker compose $COMPOSE_FILES "$@"; }

cd "$APP"
ANTERIOR=$(git rev-parse HEAD)
say "Instancia en ${ANTERIOR:0:7}; se despliega ${SHA:0:7}"

desplegar() {
  local ref=$1
  # --force: un parche aplicado a mano con aws_ec2.sh queda reemplazado por lo
  # que esta en GitHub, que es lo que la CI probo.
  git -c advice.detachedHead=false checkout --force --quiet "$ref"
  compose up -d --build --remove-orphans
}

# Lista = /health/ready responde y sirve la version del modelo aprobado en este
# commit (artifacts/metadata.json). No basta con model_loaded: si falta el
# artefacto, la API arranca a proposito con el scorer de respaldo (todo a
# revision) y tambien se declara lista. La prueba del 9-12-2026 lo encontro.
lista() {
  local hasta=$((SECONDS + ESPERA_S))
  while [ "$SECONDS" -lt "$hasta" ]; do
    if compose exec -T api python -c "
import json, sys, urllib.request
esperada = json.load(open('/app/artifacts/metadata.json'))['model_version']
r = json.load(urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=3))
sys.exit(0 if r.get('model_version') == esperada else 1)" >/dev/null 2>&1; then
      return 0
    fi
    sleep 5
  done
  return 1
}

git fetch --quiet origin
git cat-file -e "${SHA}^{commit}" || { echo "El commit $SHA no esta en origin" >&2; exit 1; }

# Variables que agregaron versiones posteriores al despliegue inicial. El resto
# del .env (claves, hash de la contrasena) lo escribio ec2_user_data.sh.
if ! grep -q '^GRAFANA_HOST=' .env; then
  HOST_DASHBOARD=$(sed -n 's/^DASHBOARD_HOST=dashboard\.//p' .env)
  echo "GRAFANA_HOST=grafana.${HOST_DASHBOARD}" >> .env
  say "Se agrego GRAFANA_HOST=grafana.${HOST_DASHBOARD} al .env"
fi
if ! grep -q '^GRAFANA_ADMIN_PASSWORD=' .env; then
  echo "GRAFANA_ADMIN_PASSWORD=$(openssl rand -hex 16)" >> .env
  say "Se genero GRAFANA_ADMIN_PASSWORD (esta en .env de la instancia)"
fi

desplegar "$SHA"
if lista; then
  # Precarga de historia para la prueba de carga; Redis no persiste a disco.
  compose exec -T api python -m src.demo.seed --users 20000 || true
  docker image prune -f >/dev/null
  say "Desplegado ${SHA:0:7}"
  compose ps --format '{{.Name}} {{.Status}}'
  exit 0
fi

say "${SHA:0:7} no quedo lista en ${ESPERA_S} s: se vuelve a ${ANTERIOR:0:7}"
compose logs --tail 40 api || true
desplegar "$ANTERIOR"
lista || say "Tampoco quedo lista la version anterior: revisar a mano"
exit 1
