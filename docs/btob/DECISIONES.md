# Decisiones

## 2026-12-07

- Este fork de Sellbird es el único centro de generación de leads. Cada canal es un módulo dentro de este repositorio.
- Una rama y un pull request por fase, contra `main` de `ceduardodch/sellbird`. Nunca contra el upstream `ethanplusai/sellbird`.
- La aprobación manual antes de enviar sigue encendida. Nadie activa el autopilot por su cuenta.
- Los datos legales de BTOB y los secretos no se commitean. Viven en `sellbird.local.yaml` y en variables de entorno.
- El servidor usa los dos CLI (Claude Code y Codex). El orden por defecto en Coolify es Claude y después Codex (`SELLBIRD_LLM_PROVIDERS=claude,codex`). El segundo solo entra si el primero falla por cupo, límite de uso, cuota o sesión. El resto de los fallos no cambia de proveedor.
- El despliegue es el de Coolify descrito en `docs/deploy-coolify.md`. Desde el agente no se despliega: no hay acceso al servidor.
