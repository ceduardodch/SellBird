# Estado

Actualiza este archivo al cerrar cada sesión de trabajo.

## 2026-12-07

**Hecho en main:** fase 1 (Apollo, búsquedas en español y Maps para Ecuador, `America/Guayaquil`, señales de cloud). El despliegue a Coolify está fusionado. Fase 2 (prompts en español y LOPDP) también está en el ejemplo de Ecuador.

**En esta rama (Codex con cuenta de ChatGPT):**

- `sellbird setup` con Codex ya no manda el pedido de prueba a Claude, y ya no propone `gpt-5.5`.
- Si el catálogo elige un modelo que la cuenta rechaza, hay un reintento sin id y el error nombra `model_not_found`.
- Los fallos de un CLI incluyen stdout y stderr. La imagen de Coolify instala `bubblewrap`.
- El compose de Coolify deja `SELLBIRD_LLM_PROVIDERS=codex`.

**Siguiente:**

1. Fusionar este pull request y redesplegar en Coolify para que el contenedor tome la imagen nueva.
2. En Coolify, confirmar `SELLBIRD_LLM_PROVIDERS=codex` y dejar `SELLBIRD_CODEX_MODEL` vacío, salvo que se quiera fijar un id que `codex exec` acepte.
3. Volver a correr `gosu sellbird python -m sellbird setup`, elegir codex y dejar el modelo en blanco.
