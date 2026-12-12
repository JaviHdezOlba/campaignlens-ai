# F5A · Preparación del despliegue en Streamlit Community Cloud

El despliegue está pendiente. La configuración inicial es una demo pública con datos sintéticos, carga de CSV y los 14 KPI. Las consultas con IA quedan deshabilitadas hasta configurar un secreto del servidor en una instancia de acceso restringido.

## 1. Instalación de producción

La raíz del repositorio contiene `app.py`, `.streamlit/config.toml` y `requirements.txt`. Este último contiene `-e .`. Setuptools instala `campaignlens-ai` y hace importable `campaignlens` desde `src/`. Las versiones y los rangos de producción se definen en `pyproject.toml`. El extra `[dev]` se instala de forma explícita para las pruebas. Los rangos permiten que las dependencias compatibles se resuelvan en cada instalación.

Community Cloud busca el manifiesto desde el directorio del archivo principal y la raíz. En este proyecto encontrará `requirements.txt` antes que `pyproject.toml`, que Setuptools sigue usando para construir el paquete. La plataforma intenta resolver los requisitos con `uv` y recurre a `pip` si es necesario. El código usa rutas relativas a `app.py` para el CSV de demo y la hoja de estilos. La instalación no requiere editar `PYTHONPATH` ni añadir `packages.txt` para los paquetes comprobados. [Dependencias en Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)

Para comprobar la instalación de producción, ejecuta estos comandos desde la raíz con un entorno limpio de Python 3.12 activado y sin `OPENAI_API_KEY`.

```bash
python --version
python -m pip install -r requirements.txt
python -m pip check
python -I -c "import campaignlens.analysis, campaignlens.workspace, duckdb, openai, streamlit"
python -m streamlit run app.py --server.address=127.0.0.1
```

## 2. Primer despliegue sin clave

1. Cuando los cambios de F5A estén integrados en `main`, inicia sesión en [Streamlit Community Cloud](https://share.streamlit.io) y conecta GitHub con acceso a `JaviHdezOlba/campaignlens-ai`.
2. Selecciona **Create app → Yup, I have an app**. Introduce `JaviHdezOlba/campaignlens-ai` en **Repository**, `main` en **Branch** y `app.py` en **Main file path**.
3. En **App URL**, elige un subdominio disponible o deja que Streamlit lo asigne. Una vez operativo, copia la URL real. Para cambiar el subdominio usa **Settings → General → App URL**.
4. En **Advanced settings**, selecciona **Python 3.12** y deja **Secrets** vacío. Pulsa **Save** y después **Deploy**. Community Cloud requiere eliminar y volver a desplegar la app para cambiar la versión de Python después de crearla.
5. Espera al arranque y ejecuta las comprobaciones del apartado 5 antes de compartir el enlace. El repositorio público da lugar a una app pública por defecto. [Crear un despliegue](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [Ajustes de la app](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/app-settings) · [Cambiar la versión de Python](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/upgrade-python)

## 3. Acceso privado y secretos del servidor

1. Antes de habilitar la IA, usa **Settings → Sharing → Who can view this app → Only specific people can view this app** y guarda. La visibilidad de la app se configura en Community Cloud aunque el repositorio siga siendo público. La plataforma permite una app privada a la vez. [Compartir la app](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app)
2. Desde **Sharing**, añade solo los correos autorizados y guarda. También puedes usar **Share → Invite**. Comprueba el acceso con una cuenta invitada y comprueba el rechazo con otra cuenta o una ventana privada sin iniciar sesión. Mantén actualizada la lista de usuarios.
3. Una vez aplicados los controles de gasto del apartado 4, abre **Settings → Secrets**. Introduce `OPENAI_API_KEY` como cadena TOML de nivel raíz. De forma opcional, añade `OPENAI_MODEL` en el mismo nivel. El modelo por defecto es `gpt-6.2-sol`. Guarda y comprueba que la app cargó la configuración. Reinicia desde **Reboot** si el proceso sigue mostrando el estado anterior. [Secretos en Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management) · [Variables de entorno de nivel raíz](https://docs.streamlit.io/develop/concepts/connections/secrets-management)

Streamlit pasa las entradas de nivel raíz al entorno del servidor. La aplicación lee la clave a través de `OPENAI_API_KEY`. Usa el panel de secretos de Streamlit para el despliegue. Mantén fuera de GitHub la clave, `.env` y `.streamlit/secrets.toml`. El repositorio ya ignora estos archivos. La aplicación presenta mensajes controlados ante errores del proveedor. La configuración local `client.showErrorDetails = "none"` muestra mensajes genéricos para excepciones no controladas. Community Cloud aplica su propia configuración de errores, por lo que corresponde comprobar la vista del usuario y los logs de esa instancia. Mantén desactivado el registro de depuración del SDK y evita volcar variables de entorno, cabeceras o peticiones. [Configuración de errores en Streamlit](https://docs.streamlit.io/develop/api-reference/configuration/config.toml#client) · [Ajustes impuestos por Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/status#configuration)

## 4. Habilitar la IA con controles de gasto

- Crea un proyecto de OpenAI dedicado a este despliegue y una clave exclusiva. Restringe los permisos de la clave a las operaciones necesarias para Responses cuando el panel permita esa granularidad. Limita el acceso a los modelos que vaya a usar la app y ajusta los límites de frecuencia del proyecto.
- Configura alertas de consumo y activa **Enforce a hard limit** en el proyecto si está disponible. Si el panel permite un límite duro propio para la clave, configúralo también. Las alertas solo notifican y la aplicación de un tope puede demorarse. Si no puedes aplicar un tope y el coste no está autorizado, deja la IA deshabilitada. [Controles de uso y gasto de OpenAI](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform)
- Revisa el consumo del proyecto tras las primeras consultas y durante la demostración. Cada envío explícito puede generar coste, incluido el único reintento elegible del SDK. Para deshabilitar la función, elimina `OPENAI_API_KEY` de **Secrets**, guarda y verifica que el botón queda deshabilitado. Revoca la clave si hay sospecha de exposición y vuelve a configurar los límites al rotarla.

## 5. Comprobaciones tras el despliegue

| Área | Comprobación |
|---|---|
| Dashboard | Abrir **Explorar la demostración**. Confirmar 840 registros, 14 KPI y los dos gráficos. La inversión total de la demo es 194.493,48 €. |
| Carga | Abrir **Gestionar datos**, subir un CSV sintético válido y comprobar que la fuente y los KPI cambian. Subir un CSV con una columna obligatoria ausente y confirmar que se muestra un error. El límite de carga es 10 MiB. |
| Demo sin clave | Entrar en **Consultas con IA**. Comprobar el aviso y el campo y botón deshabilitados. Volver a **Resumen** y comprobar que continúa disponible. |
| IA privada | Tras autorizar el coste, iniciar sesión como invitado y ejecutar «¿Qué campaña tiene mayor inversión?» con la demo. Verificar `Brand - Search`, `59.450,79 €` y el SQL en su desplegable. Comprobar que una cuenta sin acceso queda fuera. |
| Privacidad | Comprobar que los avisos indican que el CSV se procesa en el servidor. Usar datos sintéticos y evitar información sensible en las preguntas. Revisar que la interfaz y los logs de prueba no contienen credenciales ni datos cargados. |
| Disponibilidad | Abrir la URL real desde otra sesión, revisar el estado y los logs en el workspace. Volver a comprobar el arranque tras una actualización o un reinicio. |

En Community Cloud, el navegador sube el CSV al servidor remoto de Streamlit. El servidor valida el archivo y ejecuta DuckDB en memoria. A OpenAI se envían la pregunta y las instrucciones estáticas de SQL, incluidas las definiciones de métricas y el esquema. Las filas del CSV y los resultados de DuckDB se excluyen de la solicitud, que usa `store=false`. Usa datos sintéticos tanto en el archivo como en las preguntas.

## 6. Diagnóstico y actualizaciones

| Síntoma | Qué revisar |
|---|---|
| `ModuleNotFoundError: campaignlens` | En **Manage app**, comprobar en el log de compilación que la instalación empezó desde la raíz, leyó `requirements.txt` e instaló `campaignlens-ai`. Verificar que `pyproject.toml` y `src/` están en `main`. |
| Error del instalador o de una rueda binaria | Confirmar Python 3.12 y revisar el primer error de instalación. Reproducir `python -m pip install -r requirements.txt` en un entorno limpio. Revisar el soporte de la versión para Linux y la versión ABI de Python antes de cambiar restricciones. |
| No aparecen el CSV de demo o los estilos | Confirmar `app.py` como punto de entrada y que `data/demo_campaigns.csv` y `.streamlit/workspace.css` están en `main`. |
| IA deshabilitada tras configurar un secreto | Comprobar que `OPENAI_API_KEY` es una entrada de nivel raíz, que la configuración se guardó y que el proceso la recargó. Haz estas comprobaciones sin mostrar la clave. |
| Error de permiso, límite o timeout de OpenAI | Revisar el acceso al modelo, los permisos de Responses, el consumo y los límites del proyecto. Restablecer el servicio solo después de comprobar el coste autorizado. El dashboard se puede seguir usando sin la clave. |
| App inactiva o con error de recursos | Si Cloud la suspendió por inactividad, abrir la URL y pulsar **Yes, get this app back up!**. Revisar los logs en **Manage app** ante errores. Si persisten, comprobar el estado de Streamlit y usar **Reboot** cuando proceda. |

Community Cloud actualiza la app a partir de los cambios publicados en la rama configurada. Haz que cada actualización pase la CI antes de integrarla en `main` y repite las comprobaciones de arranque. Si cambia `pyproject.toml`, comprueba en el log que Community Cloud reinstaló las dependencias a partir de `requirements.txt`. Si no ocurrió, usa **Reboot** para forzar una compilación nueva. Ante una regresión, restaura la última versión comprobada desde GitHub y vuelve a validar el arranque. [Gestión y actualizaciones](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app) · [Reinicio y compilación](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/reboot-your-app) · [Diagnóstico de dependencias](https://docs.streamlit.io/knowledge-base/dependencies)

## 7. Validación de F5A

| Comprobación | Resultado |
|---|---|
| Instalación limpia en Windows, Python 3.12.10 | `uv pip install -r requirements.txt` y `python -m pip install -r requirements.txt` pasaron en dos entornos independientes. `pip check` pasó en ambos. Las importaciones funcionaron sin `PYTHONPATH` y el entorno de producción comprobado no incluyó Pytest, pytest-cov ni Ruff. |
| Compatibilidad de dependencias con Linux | `uv pip install --dry-run --reinstall --only-binary ':all:' --python-platform x86_64-manylinux_2_28 --python-version 3.12 -r requirements.txt` resolvió 48 paquetes, incluido el proyecto editable. Se comprobó la resolución de ruedas para Linux desde Windows. El equipo no tenía WSL disponible para ejecutar una instalación nativa. |
| Streamlit sin clave | Arranque local de producción, demo de 840 registros, dos gráficos y consultas deshabilitadas. AppTest comprobó los 14 KPI y la carga de un CSV sintético con una inversión de 250,00 €, sin instanciar el SDK. |
| Secreto de nivel raíz | Una instancia local con una credencial ficticia habilitó la IA, ejecutó una consulta mediante un cliente simulado y devolvió el resultado de DuckDB. La credencial quedó fuera de las respuestas y logs revisados. Las pruebas bloquearon conexiones externas. |
| Calidad | Ruff sin incidencias. Pytest con `-W error` superó 264 pruebas en 14,40 s. Benchmark F4 offline en el entorno de producción con 20/20 casos simulados. |
| Credenciales y alcance | La búsqueda por patrones de claves y cabeceras de claves privadas no encontró coincidencias en los archivos candidatos a Git. Se verificaron las reglas de exclusión de secretos y la integridad del motor analítico y las evidencias F4. |
