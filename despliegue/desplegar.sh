#!/usr/bin/env bash
# Corre EN el VPS grafitel, dentro de /opt/agentes-ai (lo copia rsync desde el repo).
#   bash despliegue/desplegar.sh
# 1) construye y levanta el contenedor; 2) instala el sitio en el nginx compartido (gop-nginx) validando
# con nginx -t antes de recargar; 3) la primera vez pide el certificado con certbot (webroot).
# Si gop-nginx se recrea, conf.d se pierde: basta con volver a correr este script.
set -euo pipefail
cd "$(dirname "$0")/.."
DOMINIO=agentes-ai.sevalenciaca.site
CONF=/etc/nginx/conf.d/agentes-ai.conf

[ -f .env ] || { echo "Falta .env (APP_USER, APP_PASSWORD)"; exit 1; }
docker compose -f compose.yaml -f compose.grafitel.yaml --profile prod up -d --build app

instalar() {  # $1 = archivo de configuración
  docker cp "$1" gop-nginx:$CONF
  if docker exec gop-nginx nginx -t; then
    docker exec gop-nginx nginx -s reload
  else
    docker exec gop-nginx rm -f $CONF
    echo "nginx -t falló: se retiró $CONF y no se recargó nada"; exit 1
  fi
}

if [ ! -f /etc/letsencrypt/live/$DOMINIO/fullchain.pem ]; then
  instalar despliegue/nginx-agentes-ai-solo-http.conf
  certbot certonly --webroot -w /var/www/certbot -d $DOMINIO --non-interactive --agree-tos \
    --register-unsafely-without-email --keep-until-expiring
fi
instalar despliegue/nginx-agentes-ai.conf

for i in $(seq 1 20); do
  [ "$(docker inspect -f '{{.State.Health.Status}}' agentes-ai-app)" = healthy ] && break; sleep 3
done
docker ps --filter name=agentes-ai-app --format '{{.Names}} {{.Status}}'
curl -fsS https://$DOMINIO/salud && echo " ← https://$DOMINIO"
