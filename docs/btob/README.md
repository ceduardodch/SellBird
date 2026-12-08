# Este fork

Sellbird, adaptado para **BTOB SAS** (Quito). BTOB es partner de AWS, Microsoft y Datadog. El trabajo de este repositorio es encontrar empresas B2B ecuatorianas que necesitan cloud, escribirles y llevar la conversación hasta una reunión.

El código upstream sigue siendo Sellbird (`ethanplusai/sellbird`). Este fork (`ceduardodch/sellbird`) es el único centro de generación de leads: correo, formularios, LinkedIn, Meta y Google Ads entran aquí como módulos, no como proyectos aparte.

La operación corre en el Coolify de [https://coolify.b2b.com.ec](https://coolify.b2b.com.ec), disparada por GitHub Actions después de que pasen los tests. El detalle está en [deploy-coolify.md](../deploy-coolify.md).

Sellbird redacta con la suscripción de Claude Code o de Codex (ChatGPT), no con una API de pago por token. En el servidor se instalan los dos CLI. Si el primero se queda sin cupo, llega al límite, o no tiene sesión, el mismo pedido se reintenta con el otro.

Empieza por [ESTADO.md](ESTADO.md) y [ROADMAP.md](ROADMAP.md). Las decisiones cerradas están en [DECISIONES.md](DECISIONES.md). Las claves, sin valores, en [CONFIGURACION.md](CONFIGURACION.md). Para traer cambios del proyecto original y seguir su estructura al ampliar el fork, consulta [UPSTREAM.md](UPSTREAM.md).
