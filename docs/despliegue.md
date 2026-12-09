# Despliegue en el VPS

**URL:** https://agentes-ai.sevalenciaca.site · **Servidor:** el VPS del grupo (alias SSH `grafitel`), Ubuntu 24.04 con Docker.

El servidor ya corre otros proyectos detrás de un nginx compartido (contenedor `gop-nginx`, puertos 80 y 443). El agente no publica puertos: su contenedor (`agentes-ai-app`) entra a la red `grafitel-shared-network` y nginx le llega por nombre.

## Publicar una versión

```bash
# desde el repo, en el computador
rsync -az --delete --exclude-from=.dockerignore --exclude .env ./ grafitel:/opt/agentes-ai/
# en el servidor
ssh grafitel 'cd /opt/agentes-ai && bash despliegue/desplegar.sh'
```

`desplegar.sh` construye la imagen, levanta el contenedor, copia `despliegue/nginx-agentes-ai.conf` a `gop-nginx:/etc/nginx/conf.d/agentes-ai.conf`, valida con `nginx -t` y solo entonces recarga. Si la validación falla, retira el archivo y no toca nada más. La primera vez pide el certificado con certbot (webroot `/var/www/certbot`); la renovación la hace el certbot del servidor, que ya recarga `gop-nginx`.

**Ojo:** `conf.d` no está montado como volumen. Si alguien recrea `gop-nginx`, el sitio desaparece hasta que se vuelva a correr `desplegar.sh`.

## Configuración

`/opt/agentes-ai/.env` (no está en el repositorio): `APP_USER`, `APP_PASSWORD`, `MODO_LLM=grabado` y, cuando el grupo lo apruebe, `ANTHROPIC_API_KEY`. Los datos del agente (checkpoints, ejecuciones, envíos simulados y grabaciones del LLM) viven en el volumen `agentes-ai_datos`.

## Operación

```bash
ssh grafitel 'docker logs --tail 100 agentes-ai-app'
ssh grafitel 'cd /opt/agentes-ai && docker compose -f compose.yaml -f compose.grafitel.yaml --profile prod restart app'
# retirar el sitio
ssh grafitel 'docker exec gop-nginx rm /etc/nginx/conf.d/agentes-ai.conf && docker exec gop-nginx nginx -t && docker exec gop-nginx nginx -s reload'
```
