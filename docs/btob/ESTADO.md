# Estado

Actualiza este archivo al cerrar cada sesión de trabajo.

## 2026-12-10

El panel HTTPS puede recordar un navegador privado durante siete días. La opción aparece al entrar con el acceso de propietario y en los controles del motor. El próximo paso es validar el primer inicio de sesión en producción tras el despliegue.

## 2026-12-08

**Despliegue:** la matriz de GitHub Actions ejecuta Linux, macOS y Windows en los PR. En los pushes a `main` corre Linux con Python 3.11 y 3.12 para validar el despliegue a Coolify.

**Fase 3, Meta:** se verificó en producción la importación de un contacto ficticio desde un formulario de prueba. Un reintento conservó solo ese lead y dejó la respuesta pendiente de revisión. La consulta automática queda apagada hasta elegir el formulario comercial.

**Fase 3, Google Ads:** se añadió la entrada por webhook con clave e IDs de formulario. El flujo conserva la atribución, registra una sola vez cada envío y exige aprobación de la primera respuesta. El botón de prueba de Google no crea un contacto. Falta instalar el cambio y probarlo desde un formulario de BTOB.

## 2026-12-07

**Hecho en main:** fase 1 (Apollo, búsquedas en español y Maps para Ecuador, `America/Guayaquil`, señales de cloud). El despliegue a Coolify está fusionado. Fase 2 (prompts en español y LOPDP) también está en el ejemplo de Ecuador.

**También en main desde el PR #4 (Codex con cuenta de ChatGPT):**

- `sellbird setup` con Codex ya no manda el pedido de prueba a Claude, y ya no propone `gpt-5.5`.
- Si el catálogo elige un modelo que la cuenta rechaza, hay un reintento sin id y el error nombra `model_not_found`.
- Los fallos de un CLI incluyen stdout y stderr. La imagen de Coolify instala `bubblewrap`.
- El compose de Coolify deja `SELLBIRD_LLM_PROVIDERS=codex`.

**Actualizaciones del proyecto original:** el 7 de diciembre, `origin/main` en `df8ff16` incluía `upstream/main` en `6b118c6` y tenía ocho commits adicionales. El proceso para futuras actualizaciones está en [UPSTREAM.md](UPSTREAM.md).

**Siguiente:** incorporar los formularios de redes como conectores de entrada de la fase 3, usando el flujo de leads existente.

**Fase 3, primer conector:** la rama de fase 3 añade la consulta de formularios instantáneos de Meta con alcance por ID, referencias de campaña y deduplicación. Las respuestas conservan la revisión manual. Falta comprobar un formulario real de prueba y completar los conectores de LinkedIn y Google Ads.
