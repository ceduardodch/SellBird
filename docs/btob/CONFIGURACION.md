# Configuración

Ningún valor real va aquí. Los secretos se cargan en Coolify o en `sellbird.local.yaml` / `.env`, que no se commitean.

## Suscripciones de redacción

| Dónde | Qué es |
|---|---|
| `brain.provider` | `claude` (defecto) o `codex`. Un solo CLI, sin reintento, si `llm.providers` está vacío y no hay `SELLBIRD_LLM_PROVIDERS` |
| `brain.model` | Id del modelo de ese proveedor. Vacío = el que elija el CLI |
| `brain.reasoning_effort` | Solo Codex: `minimal`, `low`, `medium`, `high`, `xhigh` |
| `llm.providers` | Lista, por ejemplo `[claude, codex]`. El segundo se usa si el primero falla por cupo, límite, cuota o sesión |
| `SELLBIRD_LLM_PROVIDERS` | La misma lista separada por comas. Si está puesta, gana sobre el yaml. En Coolify el defecto del compose es `codex` |
| `SELLBIRD_CODEX_MODEL` | Id de Codex cuando `brain.model` está vacío. Vacío = el modelo del CLI. `gpt-5.5` no vale en toda cuenta de ChatGPT |

Los logins no son variables: Claude queda en `/home/sellbird/.claude` y Codex en `/home/sellbird/.codex` (`CODEX_HOME`). Hay que entrar una vez dentro del contenedor (`claude` y `codex login`). Ver [deploy-coolify.md](../deploy-coolify.md).

## Proceso

| Variable | Qué es |
|---|---|
| `SELLBIRD_HOME` | Carpeta de config, prompts, skills y `data/`. En Coolify, `/var/lib/sellbird` |
| `SELLBIRD_AUTOSTART` | `1` intenta el latido al arrancar. `0` lo deja parado hasta Start |
| `SELLBIRD_PUBLISH_PORT` | Puerto del host hacia el 8080 del contenedor. Defecto `8080` |
| `SELLBIRD_WEBHOOK_SECRET` | Firma de los webhooks de eventos de Sellbird |

## Correo (elige un proveedor y ponlo en `channels.email.provider`)

`GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET` (el OAuth de Gmail usa `localhost:8765` dentro del contenedor).

`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`.

`IMAP_HOST`, `IMAP_PORT`, `IMAP_USERNAME`, `IMAP_PASSWORD` (si faltan, se reutilizan los de SMTP).

`M365_CLIENT_ID`, `M365_TENANT_ID` (callback en `localhost:8766`).

`INSTANTLY_API_KEY`.

## Verificación, warmup y cumplimiento

`REOON_API_KEY`, `ZEROBOUNCE_API_KEY`, `HUNTER_API_KEY`, `HUNTER_MONTHLY_SEARCHES`.

`PRECLEARED_API_KEY`.

`TRULYINBOX_API_KEY`, `TRULYINBOX_WORKSPACE_ID`.

## Descubrimiento

`APOLLO_API_KEY` (apagado si falta).

`DATAFORSEO_LOGIN`, `DATAFORSEO_PASSWORD`, `DATAFORSEO_SANDBOX`.

`SERPER_API_KEY`, `SCAVIO_API_KEY`, `TINYFISH_API_KEY`.

## Menciones, LinkedIn, crawl y SMS

`META_LEAD_PAGE_TOKEN` permite leer formularios de Meta. Activa la consulta automática con `inbound.meta.enabled` y declara sus IDs en `inbound.meta.form_ids`. El [flujo de leads](../inbound-leads.md#meta-instant-forms) explica la prueba manual y la aprobación de respuestas.

`GOOGLE_ADS_LEAD_KEY` protege la entrada de Google Ads. Configura `inbound.google_ads.enabled` y `inbound.google_ads.form_ids` para recibir los formularios elegidos. La [guía de leads](../inbound-leads.md#google-ads-lead-forms) explica la prueba.

`REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `YOUTUBE_API_KEY`.

`LINKEDIN_EMAIL`, `LINKEDIN_PASSWORD`.

`CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`.

`TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`, `TWILIO_MESSAGING_SERVICE_SID`.

## GitHub Actions (secretos del repositorio, no del contenedor)

`COOLIFY_GITHUB_WEBHOOK_URL` — URL de deploy que copia Coolify.

`COOLIFY_TOKEN` — opcional, header `Authorization: Bearer` si el webhook lo pide.

## Yaml que no es un secreto, pero sí es de BTOB

`persona`, `product`, `icp` (incluye `language`, `country`, `geo_coordinates`), `channels.email` (`require_approval` se queda en true), `usage.quiet_hours.timezone` (`America/Guayaquil` para Ecuador), `compliance` (dirección postal y lista de no contactar). El archivo que gana, si existe, es `sellbird.local.yaml`.

El ejemplo sin datos reales es `examples/ecuador-cloud.yaml`.
