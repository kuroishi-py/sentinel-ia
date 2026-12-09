#!/bin/bash
# Deploy de la demo local: levanta la imagen que la CI probo para el commit actual.
#
#   bash deploy/desplegar_local.sh        (en Windows, desde Git Bash)
#   make desplegar-local                  (lo mismo, donde haya make)
#
# La CI (job entregar-imagen) construye la imagen de cada commit de main,
# verifica que sirva el modelo aprobado y la guarda como artefacto del run
# (sentinel-ia-imagen-<commit>, 7 dias). Este script:
#   1. busca la corrida en verde de la CI para el commit actual;
#   2. baja el artefacto con gh (una vez; queda en reports/, que no se versiona);
#   3. lo carga en Docker y levanta el sistema con esa imagen, sin construir;
#   4. espera a que la API sirva la version del modelo de artifacts/metadata.json.
#
# Necesita gh con sesion (gh auth login). Si la CI no termino o el artefacto
# vencio, el plan B es construir en el equipo: docker compose up -d --build.

set -euo pipefail

REPO_GH=${REPO_GH:-kuroishi-py/sentinel-ia}
cd "$(dirname "$0")/.."

SHA=$(git rev-parse HEAD)
CORTO=${SHA:0:7}
RUN=$(gh run list --repo "$REPO_GH" --workflow ci --commit "$SHA" --status success \
  --json databaseId -q '.[0].databaseId')
if [ -z "$RUN" ]; then
  echo "La CI todavia no termina en verde para $CORTO. Esperar, o construir aqui: docker compose up -d --build" >&2
  exit 1
fi

DESTINO="reports/imagen-$SHA"
if [ ! -f "$DESTINO/imagen.tar.gz" ]; then
  echo "== Bajando la imagen de la corrida $RUN"
  mkdir -p "$DESTINO"
  gh run download "$RUN" --repo "$REPO_GH" -n "sentinel-ia-imagen-$SHA" -D "$DESTINO"
fi

echo "== Cargando sentinel-ia:$CORTO en Docker"
gunzip -c "$DESTINO/imagen.tar.gz" | docker load

echo "== Levantando el sistema con la imagen de la CI"
SENTINEL_IMAGE="sentinel-ia:$SHA" docker compose up -d --no-build

for _ in $(seq 1 36); do
  if docker compose exec -T api python -c "
import json, sys, urllib.request
esperada = json.load(open('/app/artifacts/metadata.json'))['model_version']
r = json.load(urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=3))
sys.exit(0 if r.get('model_version') == esperada else 1)" >/dev/null 2>&1; then
    echo "== Desplegado $CORTO con el modelo aprobado (imagen sentinel-ia:$CORTO de la CI)"
    docker compose ps --format '{{.Name}} {{.Image}} {{.Status}}'
    exit 0
  fi
  sleep 5
done
echo "La API no quedo sirviendo el modelo aprobado: docker compose logs api" >&2
exit 1
