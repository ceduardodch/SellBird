# Mantener el fork de Sellbird al día

`origin` apunta al [fork B2B](https://github.com/ceduardodch/SellBird), donde revisamos y publicamos los cambios. `upstream` apunta al [Sellbird original](https://github.com/ethanplusai/sellbird), de donde traemos mejoras. GitHub muestra otro fork como padre directo de B2B. Usamos el proyecto original como fuente de actualizaciones.

## Revisar una actualización

En una copia nueva, registra el repo original una vez.

```sh
git remote add -t main upstream https://github.com/ethanplusai/sellbird.git
```

Descarga ambas referencias y revisa la diferencia. Estos comandos dejan intactos los archivos de trabajo y las ramas locales.

```sh
git fetch --no-tags origin
git fetch --no-tags upstream
git rev-list --left-right --count origin/main...upstream/main
git log --oneline origin/main..upstream/main
git diff --stat origin/main...upstream/main
```

El primer número cuenta los commits propios del fork. El segundo cuenta los que quedan por traer. Si el segundo es cero, el fork ya incluye la versión consultada.

Cuando haya cambios por integrar, parte de `origin/main` en una rama de actualización. Cambia la fecha del ejemplo por la de la revisión.

```sh
git switch --no-track -c sync/upstream-2026-12-07 origin/main
git merge --no-ff --no-commit upstream/main
```

Revisa el resultado y adapta los conflictos a las interfaces del original conservando el comportamiento de B2B. Comprueba en especial los cambios en configuración, datos, aprobación de envíos y despliegue en Coolify. Ejecuta la suite del repo en un entorno de pruebas. Con el entorno del proyecto activo, los comandos locales son `python -m pip install -e ".[dev]"` y `python -m pytest -q`. Para cancelar una fusión en curso, usa `git merge --abort`.

Registra en el pull request el commit original integrado, los conflictos resueltos y las pruebas. El destino del PR es `main` del fork. La publicación sigue el flujo de [GitHub Actions y Coolify](../deploy-coolify.md).

## Dónde va el código nuevo

- Las llamadas a Meta, LinkedIn o Google Ads van en `sellbird/integrations/`. Cada adaptador traduce la respuesta del proveedor y entrega sus datos al flujo normal de Sellbird.
- La entrada de leads comparte `sellbird/leads.py` y el estado de Sellbird. Reutiliza el manejo de duplicados, los eventos y la aprobación de respuestas. Usa estos mismos puntos cuando sumes el origen de red, la campaña o la referencia externa.
- Los cambios en `sellbird/config.py`, el panel y las rutas existentes se limitan a los ajustes necesarios para usar el conector. Sigue las mismas convenciones de los módulos actuales. Pon ejemplos ficticios en `examples/` y las pruebas de la integración en `tests/`.
- Las opciones propias de B2B se cargan mediante `sellbird.local.yaml` y las credenciales mediante variables de entorno. La [guía de configuración](CONFIGURACION.md) registra los nombres de las variables.

La sincronización del original y cada fase funcional tienen revisiones separadas. Si Sellbird original añade una función equivalente, revisa su contrato antes de extender el código propio para aprovechar el flujo que ya ofrece.
