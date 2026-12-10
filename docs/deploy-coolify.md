# Desplegar Sellbird en Coolify

Esta guía deja Sellbird en el Coolify de [https://coolify.b2b.com.ec](https://coolify.b2b.com.ec).
El contenedor sirve el dashboard (FastAPI) y, cuando la configuración ya no es
la plantilla, arranca también el latido (`sellbird run`), que es el proceso que
busca, redacta y envía. La base SQLite y el estado viven en un volumen. Claude
Code y Codex van dentro de la imagen y usan la suscripción de quien inicia
sesión; Sellbird no llama a una API de pago por token.

El repositorio que Coolify y GitHub Actions deben usar es
**ceduardodch/sellbird**, rama **main**. El compose de esta guía es
`docker-compose.coolify.yml`. El `docker-compose.yml` de la raíz es el de un
Linux local con red del host: en Coolify no enruta el dominio.

## Qué hay en el repositorio

| Archivo | Para qué |
|---|---|
| `Dockerfile.coolify` | Imagen: Python, Chromium, nginx, Claude Code CLI, Codex CLI 0.159.3 |
| `docker-compose.coolify.yml` | Servicio, volúmenes y variables (sin valores) |
| `deploy/coolify/entrypoint.sh` | Permisos del volumen, proxy, dashboard y latido |
| `deploy/coolify/nginx.conf` | Publica el puerto 8080 y presenta el dashboard como localhost |
| `.github/workflows/tests.yml` | Linux, macOS y Windows en los PR. Linux en los pushes a `main` |
| `.github/workflows/deploy-coolify.yml` | Tras los tests de Linux en `main`, construye, prueba y avisa a Coolify |

No hay una ruta `/health`. `GET /` devuelve el HTML del dashboard, sin datos y
sin token, y el `HEALTHCHECK` de la imagen pide esa URL en el puerto 8080.
El API del panel exige una sesión válida. El webhook de Google Ads comprueba su propia
clave y se habilita por separado.

## Por qué hay un proxy

El dashboard solo escucha en `127.0.0.1:5555` y rechaza cualquier `Host` que
no sea localhost. Coolify termina el HTTPS y reenvía el dominio público. nginx,
dentro del mismo contenedor, escucha en `0.0.0.0:8080`, reescribe `Host` a
`127.0.0.1:5555` y ajusta `Origin` para que las peticiones del navegador pasen.
El puerto 5555 no se publica. Quien llegue al dominio ve la cáscara HTML. Para
leer o cambiar algo se necesita una sesión válida. Trata el token, y los logs del
contenedor, como una contraseña.

## 1. Aplicación en Coolify

1. Entra en [https://coolify.b2b.com.ec](https://coolify.b2b.com.ec).
2. En el proyecto, añade un recurso de tipo Application.
3. Origen: el repositorio de GitHub `ceduardodch/sellbird`, rama `main`.
   Tiene que ser este fork. El upstream `ethanplusai/sellbird` no tiene este
   despliegue y no es el que debe construir el servidor.
4. Build pack: **Docker Compose**.
5. Ubicación del compose: `/docker-compose.coolify.yml`.
6. Desactiva el auto deploy de Coolify. El despliegue lo dispara GitHub Actions
   cuando los tests de Linux de `main` han pasado. Si Coolify despliega en cada push,
   un commit que rompe los tests llega al servidor igual.

Alternativa, build pack **Dockerfile**:

- Dockerfile location: `/Dockerfile.coolify`
- Puerto del contenedor: `8080`
- Los volúmenes y las variables hay que crearlos en la UI (pasos 2 y 3). El
  compose ya los declara.

## 2. Volúmenes

Con el compose, Coolify crea tres volúmenes nombrados. Si usas el build pack
Dockerfile, crea el mismo almacenamiento persistente a mano. Sin esto, cada
redeploy borra la base y el inicio de sesión de Claude o Codex.

| Volumen | Montaje en el contenedor | Qué guarda |
|---|---|---|
| `sellbird-data` | `/var/lib/sellbird` | `data/sellbird.db` (y sus archivos `-wal` / `-shm`), `sellbird.yaml`, `sellbird.local.yaml`, `.env`, `prompts/`, `skills/`, tokens del dashboard, logs |
| `sellbird-claude` | `/home/sellbird/.claude` | Login de Claude Code (`.credentials.json`). `~/.claude.json` es un enlace a un archivo de este volumen |
| `sellbird-codex` | `/home/sellbird/.codex` | Login de Codex (`auth.json`) y `config.toml` |

El entrypoint hace `chown` al usuario `sellbird` (uid 1000) en cada arranque,
así que un volumen nuevo, creado como root, queda escribible. No montes todo
`/home/sellbird`: ahí está el binario de Claude instalado en la imagen
(`~/.local`), y el volumen lo taparía.

Un redeploy cambia el programa y los CLI. Estos tres volúmenes se quedan.

## 3. Variables de entorno

En Coolify → Environment Variables, crea solo las que vayas a usar. El valor
no va al git. El compose las interpola; si una clave no está, llega vacía y
esa integración queda apagada.

Marca como literal (o escribe `$$` donde haya un `$`) cualquier secreto que
lleve `$`. Compose se lo comería como interpolación.

| Variable | Cuándo |
|---|---|
| `APOLLO_API_KEY` | Descubrimiento con Apollo. Sin ella, ese proveedor no se llama |
| `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET` | Envío por Gmail. El OAuth sigue siendo un problema en el servidor; ver el paso 7 |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` | Buzón SMTP. Es la opción práctica en este servidor |
| `IMAP_HOST`, `IMAP_PORT`, `IMAP_USERNAME`, `IMAP_PASSWORD` | Lectura de respuestas. Si los omites, Sellbird reutiliza los de SMTP |
| `M365_CLIENT_ID`, `M365_TENANT_ID` | Microsoft 365. El callback también es localhost; ver el paso 7 |
| `INSTANTLY_API_KEY` | Envío legado por Instantly |
| `REOON_API_KEY`, `ZEROBOUNCE_API_KEY`, `HUNTER_API_KEY` | Verificación de correos. Sin ninguna, las direcciones quedan en `guess` y no se envían |
| `HUNTER_MONTHLY_SEARCHES` | Cupo de búsquedas de Hunter. Por defecto 25 |
| `PRECLEARED_API_KEY` | Comprobación de cold email, si la activas en la config |
| `TRULYINBOX_API_KEY`, `TRULYINBOX_WORKSPACE_ID` | Warmup |
| `DATAFORSEO_LOGIN`, `DATAFORSEO_PASSWORD`, `DATAFORSEO_SANDBOX` | Listados y rankings |
| `SERPER_API_KEY`, `SCAVIO_API_KEY`, `TINYFISH_API_KEY` | Búsqueda |
| `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `YOUTUBE_API_KEY` | Menciones |
| `LINKEDIN_EMAIL`, `LINKEDIN_PASSWORD` | Prospección con navegador. Opcional y frágil dentro de Docker |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Crawl con JavaScript al entrenar |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`, `TWILIO_MESSAGING_SERVICE_SID` | SMS, si lo usas |
| `SELLBIRD_WEBHOOK_SECRET` | Firma de los webhooks de eventos de Sellbird |
| `GOOGLE_ADS_LEAD_KEY` | Clave de entrada para los [formularios de Google Ads](inbound-leads.md#google-ads-lead-forms) |
| `SELLBIRD_AUTOSTART` | `1` (defecto) intenta el latido al arrancar. `0` lo deja parado hasta que pulses Start |
| `SELLBIRD_LLM_PROVIDERS` | Orden de CLIs, separados por coma. En este servidor el defecto del compose es `codex` (solo ChatGPT). `claude,codex` prueba el segundo si el primero falla por cupo, límite, cuota o sesión |
| `SELLBIRD_CODEX_MODEL` | Id de modelo de Codex. Vacío = el que elija el CLI. No uses `gpt-5.5`: una cuenta de ChatGPT lo rechaza |

`SELLBIRD_HOME` y `CODEX_HOME` ya van fijos en el compose. No los apuntes a otro sitio.

Coolify inyecta estas variables al crear el contenedor. Si las cambias, reinicia
la aplicación. Un `.env` dentro del volumen también se lee; si la misma clave
está en Coolify y en el archivo, gana la del entorno del contenedor hasta que
el dashboard reescriba el archivo.

El entrypoint crea `/var/lib/sellbird/.env` vacío la primera vez. Así el latido
no se niega a arrancar solo porque las claves viven en Coolify.

## 4. Dominio

1. En la aplicación, asigna el dominio (el que apunte a este Coolify) y el
   puerto del contenedor **8080**.
2. Deja que Coolify pida el certificado HTTPS.
3. El health check, si lo pides a mano, es `GET /` en el puerto 8080. Una
   respuesta 200 es la cáscara HTML. Un 4xx o un 5xx debe marcar el contenedor
   como enfermo.
4. Si el proxy de Coolify no alcanza la app y el compose publica `8080:8080`
   en el host, puedes quitar la clave `ports` y dejar solo `expose: ["8080"]`,
   o cambiar el lado izquierdo con `SELLBIRD_PUBLISH_PORT`. El derecho sigue
   siendo 8080.

Abre el dominio en el navegador solo después del primer arranque, con el token
del paso 6. La raíz sin token enseña la pantalla, y el API responde 401.

## 5. Webhook en GitHub

GitHub Actions ejecuta los tests con Python 3.11 y 3.12 en Linux, macOS y
Windows para cada PR. Un push a `main` ejecuta las dos pruebas de Linux.
Cuando ambas pasan, `deploy-coolify.yml` construye la imagen, comprueba que
el dashboard responde y hace `POST` al webhook. El workflow conserva el
disparo manual para recuperar un despliegue.

1. En Coolify, abre la aplicación → Webhooks y copia la URL de deploy
   (a veces se llama Manual webhook o Deploy webhook). No la pegues en el
   repositorio, en un commit ni en el chat.
2. En GitHub, en `ceduardodch/sellbird` → Settings → Secrets and variables →
   Actions → New repository secret:
   - Nombre: `COOLIFY_GITHUB_WEBHOOK_URL`
   - Valor: esa URL
3. Si Coolify te da un token aparte para el header `Authorization: Bearer`,
   crea otro secreto: `COOLIFY_TOKEN`. Si la URL ya lleva el secreto, no hace
   falta.
4. Fusiona este cambio en `main`. El push lanza los tests de Linux. Si pasan, `deploy-coolify`
   construye y llama al webhook. Si el secreto todavía no existe, ese job
   falla en el último paso y Coolify no recibe nada: cuando el secreto esté,
   lanza el workflow a mano (Actions → deploy-coolify → Run workflow).

El `POST` usa `curl -L --post301 --post302 --post303`. Si Cloudflare responde
301 con una página HTML, curl sigue el redirect y reenvía el POST. El job
imprime `HTTP status:` con el código final y **falla si no es 2xx**. Un 301
no cuenta como despliegue hecho.

## 6. Primer arranque y token

Despliega una vez desde Coolify (Deploy) para crear el contenedor y los
volúmenes, o espera al webhook cuando el secreto ya exista.

En los logs verás una línea como:

```text
http://127.0.0.1:5555/#token=...
```

Esa URL es de dentro del contenedor. En tu navegador abre:

```text
https://TU-DOMINIO/#token=EL-MISMO-TOKEN
```

El token va después de `#`. El navegador no lo envía al servidor. Quien pueda
leer los logs de Coolify puede abrir el dashboard: no reenvíes ese log.

En tu navegador privado, marca **Remember this browser for 7 days** al entrar
con el token de propietario. Si ya entraste así, pulsa **Remember this browser**
en **Set up → Engine**. El navegador puede volver a abrir el dominio sin el
token durante siete días. En la misma sección puedes cerrar la sesión. Solo se
recuerda un navegador a la vez.

Para girar el token, borra `/var/lib/sellbird/data/dashboard-token` y reinicia.
El siguiente arranque escribe otro y revoca el acceso del navegador recordado.

La primera vez el entrypoint copia `sellbird.yaml`, `prompts/` y `skills/` al
volumen si faltan. No pisa los que ya editaste. La compañía de la plantilla
sigue siendo `Your Company`, así que el latido sale enseguida y lo deja escrito
en `/var/lib/sellbird/data/sellbird.log`. El dashboard sí se queda en marcha.

## 7. Configurar y entrar en Claude o Codex

Abre la terminal del contenedor en Coolify (entra como root) y pasa al usuario
de la app:

```bash
gosu sellbird bash
python -m sellbird setup
```

El asistente escribe en el volumen. Cuando `persona.company` ya no sea
`Your Company`, reinicia la aplicación en Coolify: con `SELLBIRD_AUTOSTART=1`
el latido se queda corriendo. También puedes pulsar Start en el dashboard; Stop
lo para hasta el próximo reinicio del contenedor.

Inicio de sesión, una vez. Los archivos quedan en los volúmenes y sobreviven
a los redeploys.

Este servidor usa solo Codex (ChatGPT). La imagen también trae Claude Code,
por si más adelante hay una sesión de Claude, y `bubblewrap`, que Codex usa
para el sandbox de solo lectura.

En la terminal del contenedor, como `sellbird`:

```bash
gosu sellbird bash
codex login
```

`codex login` imprime una URL (y a veces un código). Ábrela en el navegador
de tu ordenador. La sesión queda en `/home/sellbird/.codex/auth.json`
(`cli_auth_credentials_store = "file"`). No hace falta `claude` si no hay
plan de Claude. El compose define `SELLBIRD_LLM_PROVIDERS=codex`, así que
Sellbird no llama a Claude. Deja `SELLBIRD_CODEX_MODEL` vacío para usar el
modelo por defecto del CLI (en una cuenta de ChatGPT puede ser
`gpt-6.1-terra`). `gpt-5.5` responde `model_not_found`. Comprueba sin
depender del asistente:

```bash
gosu sellbird python -m sellbird status --check
```

La imagen instala Codex **0.159.3** porque Sellbird rechaza cualquier otra
versión. Claude Code entra por el instalador oficial en el momento del build;
reconstruir la imagen lo actualiza.

Gmail y Microsoft 365 abren el callback en el localhost del contenedor
(`http://localhost:8765` y `http://localhost:8766`). Desde tu portátil esa
puerta no llega al contenedor. En este servidor el camino directo es SMTP +
IMAP. Si necesitas Gmail o Microsoft 365, haz el `auth` con un túnel hasta
ese puerto, o déjalo para una máquina donde el navegador y Sellbird sean el
mismo equipo.

LinkedIn usa Chromium, que va en la imagen. El compose reserva 1 GB de
`/dev/shm`. Si el navegador no arranca por el sandbox del contenedor, el resto
de Sellbird sigue sirviendo.

## 8. Qué hace el latido

`sellbird run` es el único worker: cada ciclo mira quiet hours y cupo, y luego
descubre, redacta, envía y lee respuestas. No hay un segundo servicio. El
dashboard lo arranca y lo para. Con `SELLBIRD_AUTOSTART=1` el entrypoint lanza
un intento al crear el contenedor.

Los envíos siguen pidiendo aprobación en el Outbox hasta que tú pongas
autopilot en el dashboard (Settings → Sending) o en el yaml del volumen.

## Comprobaciones

Dentro de la red del contenedor, o contra el puerto publicado:

- `GET /` → 200, HTML, sin datos.
- `GET /api/stats` con el dominio público, sin token → 401, no 400.
- `GET /api/stats` directo a `127.0.0.1:5555` con un `Host` público → 400.
  Eso demuestra que el dashboard no se abrió; solo el proxy lo presenta.

En local, tras construir:

```bash
docker build -f Dockerfile.coolify -t sellbird:coolify .
docker run -d --name sellbird-smoke -p 8080:8080 sellbird:coolify
bash deploy/coolify/smoke.sh 8080 sellbird-smoke
docker rm -f sellbird-smoke
```

## Lista antes de darlo por desplegado

1. La app de Coolify apunta a `ceduardodch/sellbird`, rama `main`, con
   `docker-compose.coolify.yml` o `Dockerfile.coolify`.
2. Existen los tres montajes: `/var/lib/sellbird`, `/home/sellbird/.claude`,
   `/home/sellbird/.codex`.
3. Las claves (como mínimo el proveedor de correo, un verificador y, si lo
   usas, `APOLLO_API_KEY`) están en Coolify, no en el repositorio.
4. El dominio usa HTTPS y el puerto 8080. El health check es `GET /`.
5. El auto deploy de Coolify está apagado.
6. El secreto `COOLIFY_GITHUB_WEBHOOK_URL` (y `COOLIFY_TOKEN` si aplica) está
   en GitHub Actions de este fork.
7. Un push a `main` con los tests de Linux en verde termina con `HTTP status:` 2xx en el job
   `deploy-coolify`. Un 301 falla el job.
8. Entraste una vez con `claude` y, si vas a usar Codex, con `codex login`,
   en la terminal del contenedor.
9. Corriste `sellbird setup` (o editaste el yaml del volumen) hasta que la
   compañía ya no es `Your Company`, y reiniciaste para dejar el latido en marcha.
10. Abriste `https://TU-DOMINIO/#token=...` con el token de los logs.
