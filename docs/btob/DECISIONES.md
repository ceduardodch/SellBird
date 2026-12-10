# Decisiones

## 2026-12-10 — Sesión del navegador

- El propietario puede recordar un navegador privado durante siete días. El servidor conserva solo la huella de la sesión. Cerrar sesión o recordar otro navegador revoca la anterior. Las pestañas abiertas por el agente siguen usando su sesión temporal.

## 2026-12-08 — Pruebas de producción

- El despliegue automático a Coolify depende de las pruebas de Linux en el push a `main`. La comprobación de macOS y Windows corre en los PR junto con Linux.

## 2026-12-08 — Formularios de Google Ads

- Google Ads entrega los formularios a un webhook HTTPS. Sellbird comprueba una clave propia y los IDs de formulario. La prueba del editor no deja contactos. Las respuestas de producción pasan por revisión.

## 2026-12-07

- Este fork de Sellbird es el único centro de generación de leads. Cada canal es un módulo dentro de este repositorio.
- Una rama y un pull request por fase, contra `main` de `ceduardodch/sellbird`. Nunca contra el upstream `ethanplusai/sellbird`.
- La aprobación manual antes de enviar sigue encendida. Nadie activa el autopilot por su cuenta.
- Los datos legales de BTOB y los secretos no se commitean. Viven en `sellbird.local.yaml` y en variables de entorno.
- El servidor usa los dos CLI (Claude Code y Codex). El orden por defecto en Coolify es Claude y después Codex (`SELLBIRD_LLM_PROVIDERS=claude,codex`). El segundo solo entra si el primero falla por cupo, límite de uso, cuota o sesión. El resto de los fallos no cambia de proveedor.

## 2026-12-07 — Codex solo en BTOB

- BTOB no tiene plan de Claude. En Coolify, `SELLBIRD_LLM_PROVIDERS=codex`. El asistente de setup prueba el CLI que se acaba de elegir, no la lista del contenedor.
- No se fija `gpt-5.5`. Una cuenta de ChatGPT lo rechaza (`model_not_found`). El modelo es el que elige Codex si `brain.model` y `SELLBIRD_CODEX_MODEL` están vacíos. Si el catálogo propone un id que la cuenta no tiene, Sellbird reintenta una vez sin id.
- Un fallo de CLI se registra con el nombre del proveedor y el final de stdout y de stderr. Un stderr vacío ya no cuenta como «no pasó nada».
- El despliegue es el de Coolify descrito en `docs/deploy-coolify.md`. Desde el agente no se despliega: no hay acceso al servidor.

## Sincronización con Sellbird original

- Git usa `origin` para el fork B2B y `upstream` para el proyecto original. Cada actualización se revisa en una rama creada desde `origin/main`, con su propio pull request.
- Los canales nuevos reutilizan los flujos de Sellbird. La fase de redes añadirá conectores para convertir los formularios de cada proveedor al modelo de entrada existente y conservar el origen de cada contacto. Consulta [UPSTREAM.md](UPSTREAM.md).

## 2026-12-07 — Formularios de Meta

- La primera versión consulta formularios con IDs configurados por el operador. Así usa la API oficial dentro del ciclo actual de Sellbird y su entrada de leads. El comando manual permite validar antes de activar la consulta periódica.
