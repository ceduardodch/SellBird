# Estado

Actualiza este archivo al cerrar cada sesión de trabajo.

## 2026-12-07

**Hecho en main:** fase 1 (Apollo, búsquedas en español y Maps para Ecuador, `America/Guayaquil`, señales de cloud).

**En el pull request de despliegue (esta rama):**

- Imagen `Dockerfile.coolify`, compose, volúmenes y workflow que hace POST al webhook de Coolify y falla si la respuesta final no es 2xx.
- Claude Code y Codex 0.159.3 dentro de la imagen. Los logins viven en volúmenes.
- Orden de proveedores configurable. En Coolify el defecto es `claude,codex`, con reintento del mismo pedido si el primero se queda sin cupo o sin sesión.
- Esta carpeta `docs/btob/` y `AGENTS.md`.

**Siguiente:**

1. Fusionar el pull request en `main` de este fork.
2. En Coolify y en GitHub, la lista de [deploy-coolify.md](../deploy-coolify.md) (volúmenes, variables, dominio, secreto del webhook, un login de cada CLI, `sellbird setup`).
3. Fase 2, en su propia rama: prompts en español por señal de cloud y pie LOPDP.
