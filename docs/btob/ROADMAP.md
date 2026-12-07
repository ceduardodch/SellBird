# Hoja de ruta

Cada fase es una rama y un pull request contra `main` de `ceduardodch/sellbird`. No contra el upstream.

## Fase 1 — fusionada

Apollo como fuente de empresas y personas. Búsquedas en español y de Google Maps para Ecuador. Zona `America/Guayaquil`. Señales de cloud (AWS, Microsoft, Datadog y el resto del catálogo que ya sabe leer un sitio).

El ejemplo de campaña está en `examples/ecuador-cloud.yaml` (datos de ficción; la configuración real va en `sellbird.local.yaml`).

## Fase 2 — pull request siguiente

Prompts del redactor en español, según la señal de cloud que se haya visto, y el pie de cumplimiento LOPDP. No forma parte del despliegue a Coolify.

## Fase 3

Formularios de entrada desde LinkedIn, Meta (Facebook e Instagram) y Google Ads hacia Sellbird, con una etiqueta de origen en el lead.

## Fase 4

Empujar audiencias a LinkedIn, Meta y Google Ads. Revisar si los anuncios de ChatGPT están disponibles para Ecuador.

## Despliegue

Imagen y compose para Coolify en [https://coolify.b2b.com.ec](https://coolify.b2b.com.ec), y el workflow de GitHub Actions que llama al webhook cuando los tests de `main` pasan. Guía: [deploy-coolify.md](../deploy-coolify.md).
