# Despliegue de CampaignLens AI en Streamlit Community Cloud

CampaignLens AI dispone de dos instancias desplegadas en Streamlit Community Cloud con Python 3.12 y `app.py` como punto de entrada. El registro de puesta en servicio incluye comprobaciones funcionales de ambas instancias.

| Instancia | Rama en GitHub | Acceso y funciones |
|---|---|---|
| [Demo pública](https://campaignlens-ai.streamlit.app/) | `main` | Demo sintética, CSV, 14 KPI, comparaciones, informes, calidad y cinco consultas preparadas. Consulta libre con IA deshabilitada. |
| [Demo privada con IA](https://campaignlens-ai-evaluacion.streamlit.app/) | `deploy/evaluacion` | Acceso por invitación. Incluye el dashboard, la carga de CSV y consultas reales mediante OpenAI. |

Cada rama se actualiza por separado. Comprueba qué revisión utiliza cada instancia antes de comparar sus funciones. La configuración de acceso y secretos se gestiona por instancia en Community Cloud.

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

## 2. Reproducir el despliegue desde GitHub

1. Inicia sesión en [Streamlit Community Cloud](https://share.streamlit.io) y conecta GitHub con acceso a `JaviHdezOlba/campaignlens-ai`.
2. Selecciona **Create app → Yup, I have an app**. Introduce `JaviHdezOlba/campaignlens-ai` en **Repository**, `main` para la pública o `deploy/evaluacion` para la privada en **Branch**, y `app.py` en **Main file path**.
3. En **App URL**, elige un subdominio disponible. La URL efectiva se consulta en **Settings → General → App URL**.
4. En **Advanced settings**, selecciona **Python 3.12** y deja **Secrets** vacío durante el arranque inicial. Pulsa **Save** y después **Deploy**. Cambiar la versión de Python requiere recrear la instancia.
5. Una app creada desde un repositorio público es pública por defecto. Para la instancia con IA, configura primero el acceso privado y verifica las invitaciones. Después aplica los controles de gasto y configura el secreto. Ejecuta las comprobaciones del apartado 5 antes de distribuir el enlace. [Crear un despliegue](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [Ajustes de la app](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/app-settings) · [Cambiar la versión de Python](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/upgrade-python)

## 3. Acceso privado y secretos del servidor

1. Antes de habilitar la IA, usa **Settings → Sharing → Who can view this app → Only specific people can view this app** y guarda. La visibilidad de la app se configura en Community Cloud aunque el repositorio siga siendo público. La plataforma permite una app privada a la vez. [Compartir la app](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app)
2. Desde **Sharing**, añade solo los correos autorizados y guarda. También puedes usar **Share → Invite**. Comprueba el acceso con una cuenta invitada y comprueba el rechazo con otra cuenta o una ventana privada sin iniciar sesión. Mantén actualizada la lista de usuarios.
3. Una vez aplicados los controles de gasto del apartado 4, abre **Settings → Secrets**. Introduce `OPENAI_API_KEY` como cadena TOML de nivel raíz. De forma opcional, añade `OPENAI_MODEL` en el mismo nivel. El modelo por defecto es `gpt-6.2-sol`. Guarda y comprueba que la app cargó la configuración. Reinicia desde **Reboot** si el proceso sigue mostrando el estado anterior. [Secretos en Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management) · [Variables de entorno de nivel raíz](https://docs.streamlit.io/develop/concepts/connections/secrets-management)

Streamlit pasa las entradas de nivel raíz al entorno del servidor. La aplicación lee la clave a través de `OPENAI_API_KEY`. Usa el panel de secretos de Streamlit para el despliegue. Mantén fuera de GitHub la clave, `.env` y `.streamlit/secrets.toml`. El repositorio ya ignora estos archivos. La aplicación presenta mensajes controlados ante errores del proveedor. La configuración local `client.showErrorDetails = "none"` muestra mensajes genéricos para excepciones no controladas. Community Cloud aplica su propia configuración de errores, por lo que corresponde comprobar la vista del usuario y los logs de esa instancia. Mantén desactivado el registro de depuración del SDK y evita volcar variables de entorno, cabeceras o peticiones. [Configuración de errores en Streamlit](https://docs.streamlit.io/develop/api-reference/configuration/config.toml#client) · [Ajustes impuestos por Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/status#configuration)

## 4. Habilitar la IA con controles de gasto

La instancia privada usa un proyecto exclusivo de OpenAI, con acceso al modelo `gpt-6.2-sol`. El registro de puesta en servicio recoge un límite de proyecto de **5 USD** y un límite estricto adicional de **3 USD** para su clave de API. También registra **dos solicitudes reales** desde la instancia privada. La aplicación de los límites puede demorarse, por lo que corresponde supervisar el uso real. [Controles de uso y gasto de OpenAI](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform)

- Crea un proyecto de OpenAI dedicado a este despliegue y una clave exclusiva. Restringe los permisos de la clave a las operaciones necesarias para Responses cuando el panel permita esa granularidad. Limita el acceso a los modelos que vaya a usar la app y ajusta los límites de frecuencia del proyecto.
- Configura alertas de consumo y activa **Enforce a hard limit** en el proyecto si está disponible. Si el panel permite un límite duro propio para la clave, configúralo también. Las alertas solo notifican y la aplicación de un tope puede demorarse. Si no puedes aplicar un tope y el coste no está autorizado, deja la IA deshabilitada. [Controles de uso y gasto de OpenAI](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform)
- Revisa el consumo del proyecto tras las primeras consultas y durante la demostración. Cada envío explícito puede generar coste, incluido el único reintento elegible del SDK. Para deshabilitar la función, elimina `OPENAI_API_KEY` de **Secrets**, guarda y verifica que **Ejecutar consulta** queda deshabilitado. Las consultas preparadas funcionan sin clave. Revoca la clave si hay sospecha de exposición y vuelve a configurar los límites al rotarla.

## 5. Comprobaciones tras el despliegue

La comprobación funcional comunicada para Community Cloud cubrió el dashboard y la carga de CSV en la instancia pública, con la IA deshabilitada, y las consultas reales en la privada. Las dos solicitudes observadas corresponden a esa verificación de despliegue. La [evaluación experimental F4](F4_RESULTS.md) se realizó por separado sobre un protocolo fijo de 20 preguntas. Durante el cierre documental, ambas URL devolvieron HTTP 200 tras las redirecciones de la plataforma. La comprobación de las vistas y consultas se ejecutó en una instancia local con proveedor simulado.

| Área | Comprobación |
|---|---|
| Dashboard | Abrir **Explorar la demostración**. Confirmar 840 registros, 14 KPI y los dos gráficos. La inversión total de la demo es 194.493,48 €. |
| Carga | Abrir **Gestionar datos**, subir un CSV sintético válido y comprobar que la fuente y los KPI cambian. Subir un CSV con una columna obligatoria ausente y confirmar que se muestra un error. El límite de carga es 10 MiB. |
| Comparación e informe | En la demo, elegir **Comparar → Periodos → Todo el CSV**. Con 30 días, comprobar 398 y 492 conversiones y descargar el informe. Con 7 días, comprobar que se omiten las diferencias por falta de cobertura equivalente. |
| Calidad | En **Gestionar datos**, elegir **Probar ejemplo con avisos** y comprobar en **Calidad** que los registros 3 y 4 figuran entre los avisos. Volver a la demo. |
| Demo sin clave | Entrar en **Consultas**, elegir **Mayor inversión por campaña** y pulsar **Ver resultado**. Confirmar `Brand - Search`, 59.450,79 € y el SQL predefinido. Verificar el aviso de IA y que el campo de texto libre y **Ejecutar consulta** están deshabilitados. |
| IA privada | Tras autorizar el coste, iniciar sesión como invitado y ejecutar «¿Qué campaña tiene mayor inversión?» con la demo. Verificar `Brand - Search`, `59.450,79 €` y el SQL en su desplegable. Comprobar que una cuenta sin acceso queda fuera. |
| Privacidad | Comprobar que los avisos indican que el CSV se procesa en el servidor. Usar datos sintéticos y evitar información sensible en las preguntas. Revisar que la interfaz y los logs de prueba no contienen credenciales ni datos cargados. |
| Disponibilidad | Abrir la URL real desde otra sesión, revisar el estado y los logs en el workspace. Volver a comprobar el arranque tras una actualización o un reinicio. |

En Community Cloud, el navegador sube el CSV al servidor remoto de Streamlit. El servidor valida el archivo y ejecuta DuckDB en memoria. A OpenAI se envían la pregunta y las instrucciones estáticas de SQL, incluidas las definiciones de métricas y el esquema. Las filas del CSV y los resultados de DuckDB se excluyen de la solicitud, que usa `store=false`. Usa datos sintéticos tanto en el archivo como en las preguntas.

## 6. Diagnóstico y actualizaciones

| Síntoma | Qué revisar |
|---|---|
| `ModuleNotFoundError: campaignlens` | En **Manage app**, comprobar en el log de compilación que la instalación empezó desde la raíz, leyó `requirements.txt` e instaló `campaignlens-ai`. Verificar que `pyproject.toml` y `src/` están en `main`. |
| Error del instalador o de una rueda binaria | Confirmar Python 3.12 y revisar el primer error de instalación. Reproducir `python -m pip install -r requirements.txt` en un entorno limpio. Revisar el soporte de la versión para Linux y la versión ABI de Python antes de cambiar restricciones. |
| No aparecen el CSV de demo o los estilos | Confirmar `app.py` como punto de entrada y que `data/demo_campaigns.csv`, `docs/examples/quality-review.csv`, `.streamlit/workspace.css` y `.streamlit/report.css` están en la rama desplegada. |
| IA deshabilitada tras configurar un secreto | Comprobar que `OPENAI_API_KEY` es una entrada de nivel raíz, que la configuración se guardó y que el proceso la recargó. Haz estas comprobaciones sin mostrar la clave. |
| Error de permiso, límite o timeout de OpenAI | Revisar el acceso al modelo, los permisos de Responses, el consumo y los límites del proyecto. Restablecer el servicio solo después de comprobar el coste autorizado. El dashboard se puede seguir usando sin la clave. |
| App inactiva o con error de recursos | Si Cloud la suspendió por inactividad, abrir la URL y pulsar **Yes, get this app back up!**. Revisar los logs en **Manage app** ante errores. Si persisten, comprobar el estado de Streamlit y usar **Reboot** cuando proceda. |

Community Cloud actualiza cada app desde su rama configurada. Usa `main` como fuente de cambios comunes. Tras pasar la CI y comprobar la demo pública, compara `main` con `deploy/evaluacion` y promueve explícitamente la revisión aprobada a la rama de la instancia privada. Si `deploy/evaluacion` solo está retrasada, actualízala por avance rápido. Si las ramas divergen, revisa las diferencias antes de integrar y documenta cualquier excepción. Registra el commit de cada instancia y repite las comprobaciones de acceso, dashboard e IA según corresponda. Mantén las diferencias de acceso y secretos en Community Cloud.

Para revisar qué commits y archivos difieren antes de actualizar la rama de la instancia privada, ejecuta desde el repositorio.

```bash
git fetch origin
git log --left-right --oneline origin/deploy/evaluacion...origin/main
git diff --stat origin/deploy/evaluacion origin/main
```

Si cambia `pyproject.toml`, comprueba en el log de cada instancia que Community Cloud reinstaló las dependencias desde `requirements.txt`. Usa **Reboot** para forzar una compilación nueva si hace falta. Ante una regresión, restaura la última revisión comprobada de la rama afectada y verifica el arranque. [Gestión y actualizaciones](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app) · [Reinicio y compilación](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/reboot-your-app) · [Diagnóstico de dependencias](https://docs.streamlit.io/knowledge-base/dependencies)

## 7. Validación de F5A

| Comprobación | Resultado |
|---|---|
| Instalación limpia en Windows, Python 3.12.10 | `uv pip install -r requirements.txt` y `python -m pip install -r requirements.txt` pasaron en dos entornos independientes. `pip check` pasó en ambos. Las importaciones funcionaron sin `PYTHONPATH` y el entorno de producción comprobado no incluyó Pytest, pytest-cov ni Ruff. |
| Compatibilidad de dependencias con Linux | `uv pip install --dry-run --reinstall --only-binary ':all:' --python-platform x86_64-manylinux_2_28 --python-version 3.12 -r requirements.txt` resolvió 48 paquetes, incluido el proyecto editable. Se comprobó la resolución de ruedas para Linux desde Windows. El equipo no tenía WSL disponible para ejecutar una instalación nativa. |
| Streamlit sin clave | Arranque local de producción, demo de 840 registros, dos gráficos y consultas deshabilitadas. AppTest comprobó los 14 KPI y la carga de un CSV sintético con una inversión de 250,00 €, sin instanciar el SDK. |
| Secreto de nivel raíz | Una instancia local con una credencial ficticia habilitó la IA, ejecutó una consulta mediante un cliente simulado y devolvió el resultado de DuckDB. La credencial quedó fuera de las respuestas y logs revisados. Las pruebas bloquearon conexiones externas. |
| Calidad | Ruff sin incidencias. Pytest con `-W error` superó 264 pruebas en 14,40 s. Benchmark F4 offline en el entorno de producción con 20/20 casos simulados. |
| Credenciales y alcance | La búsqueda por patrones de claves y cabeceras de claves privadas no encontró coincidencias en los archivos candidatos a Git. Se verificaron las reglas de exclusión de secretos y la integridad del motor analítico y las evidencias F4. |
