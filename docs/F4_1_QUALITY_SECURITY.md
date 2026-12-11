# F4.1 · Calidad, seguridad e integración continua

Validación del 11 de diciembre de 2026 en la rama `feat/f4-1-quality`, sobre el commit estable `71b5cca4d281d895242b868a4a664439e0720340`. La revisión abarca el código, las pruebas y las dependencias instaladas en el entorno de desarrollo Windows. La [metodología de F4](F4_EVALUATION.md) y la [evidencia de su ejecución real](evidence/f4_live_2026-12-11.json) permanecen congeladas.

## Controles de aplicación

| Área | Control y comprobación |
|---|---|
| Credenciales | La aplicación obtiene `OPENAI_API_KEY` del proceso. Los errores previstos del proveedor se convierten en mensajes controlados. La petición usa `store=False` y envía la pregunta junto con las instrucciones y el esquema, dejando el CSV y sus resultados en local. El escaneo por patrones de los 48 archivos versionados al inicio no encontró coincidencias de claves OpenAI, tokens GitHub, claves AWS, cabeceras Bearer o claves privadas. Se verificaron las exclusiones de `.env`, `.env.local` y `.streamlit/secrets.toml`. |
| Validación de SQL | SQLGlot aplica una lista de estructuras y funciones permitidas. Admite un único `SELECT` sobre `campaigns` con las columnas canónicas. Limita la entrada a 8.192 caracteres y la salida a 1.000 filas. DuckDB vuelve a comprobar el tipo y el número de sentencias antes de ejecutar. Se conservó la política SQL de F2A y su batería de pruebas. |
| Ejecución y recursos | DuckDB abre una conexión en memoria por consulta, registra solo las columnas canónicas y bloquea la configuración. Aplica un plazo de 5 s, un hilo y un límite de memoria gestionada de 256 MB. Se comprobó la configuración efectiva que deshabilita el acceso externo, los escaneos implícitos de objetos Python, la carga e instalación automáticas de extensiones y el uso de almacenamiento temporal. Se añadió cobertura del rechazo de esquemas incompletos o duplicados antes de abrir DuckDB. |
| CSV no confiable | Se conserva el máximo de 10 MiB. Se comprueba el tamaño antes de copiar o leer las entradas cuyo tamaño puede determinarse, se acota la lectura de archivos y flujos y se comprueba de nuevo el tamaño recibido. La validación conserva UTF-8, cabeceras, ancho de fila y tipos canónicos. Los errores del parser se presentan sin adjuntar los detalles internos. |
| Exactitud de recuentos | Cada recuento debe ser un entero exacto entre 0 y 2⁶³−1. Se evita el redondeo durante la validación y se suman los recuentos de los KPI con enteros Python para evitar desbordamientos. Se conservan las fórmulas de los ratios. Las pruebas cubren precisión en los límites, sumas grandes y recuperación de Streamlit tras un CSV inválido, sin solicitudes al proveedor. |
| Importes y agregados | La validación de `spend` y `revenue` comprueba el signo en el texto original. Rechaza tanto los subnormales negativos como importes más pequeños, por ejemplo `-1e-500`, que se convertirían en `-0.0`. Se rechazan los CSV cuyo total monetario desborda `float64`, incluidos casos en que el redondeo de la suma de Pandas oculta el desbordamiento. El mensaje de validación identifica la columna. |
| Ratios y CPM | Los ratios no finitos se muestran como `N/D`. Si multiplicar la inversión por 1.000 desborda, el CPM reescala el denominador para recuperar el resultado cuando es representable. Se comprobó que los 14 KPI de los 840 registros de la demo coinciden exactamente con los de la versión anterior al ajuste. |

## Pruebas y análisis estático

| Comprobación | Resultado |
|---|---|
| Línea base, Windows con Python 3.12.10 | 222 tests superados con advertencias tratadas como errores |
| Suite completa, Windows con Python 3.12.10 | 254 tests superados con advertencias tratadas como errores y cobertura de ramas |
| Suite completa, Windows con Python 3.13.14 | 254 tests superados con advertencias tratadas como errores |
| Ruff 0.17.7 | Sin incidencias. Se corrigieron un nombre de variable ambiguo y dos importaciones sin uso. |
| actionlint 1.7.12 | Workflow validado localmente |
| Benchmark F4 offline | 20/20 casos con proveedor simulado. 16/16 consultas analíticas y 4/4 rechazos correctos. Código de salida 0. |

Ruff comprueba errores sintácticos y de nombres, importaciones sin uso y tres riesgos frecuentes de Python, relacionados con valores predeterminados y captura de variables de un bucle. No se aplica un formateador ni un conjunto amplio de reglas de estilo. [Reglas de Ruff](https://docs.astral.sh/ruff/rules/)

### Cobertura

Medida en Windows con Python 3.12.10, pytest-cov 7.1.0 y coverage.py 7.18.0 sobre `app.py` y `src/campaignlens`. Cobertura global combinada del **92,63 %**, con **94,82 %** de sentencias (1.153/1.216) y **86,91 %** de ramas (405/466). La cobertura por módulo combina sentencias y ramas.

| Módulo | Cobertura |
|---|---:|
| `app.py` | 96,10 % |
| `__init__.py` | 100 % |
| `analysis.py` | 100 % |
| `benchmark.py` | 88,13 % |
| `benchmark_client.py` | 93,50 % |
| `benchmark_compare.py` | 88,17 % |
| `benchmark_oracle.py` | 100 % |
| `charts.py` | 92,68 % |
| `data_loader.py` | 93,72 % |
| `db.py` | 93,94 % |
| `demo_queries.py` | 100 % |
| `explanations.py` | 92,86 % |
| `llm_client.py` | 92,25 % |
| `metrics.py` | 100 % |
| `presentation.py` | 89,73 % |
| `schema.py` | 100 % |
| `sql_validator.py` | 96,55 % |

Quedan sin cubrir ramas defensivas poco frecuentes del validador, el rechazo adicional de DuckDB cuando su analizador discrepa de SQLGlot y combinaciones de respuestas incompletas del SDK. El CLI y el comparador del benchmark tienen ramas pendientes en la gestión de errores y de formas de resultados. La cobertura se publica sin umbral para poder valorar esas rutas por el impacto de su fallo.

## Auditoría de dependencias

Se usó pip-audit 2.10.1 desde un entorno separado con el servicio OSV. Se escanearon las versiones exactas de los 56 paquetes instalados en el entorno de Python 3.12, incluidas las dependencias transitivas y de desarrollo. Se excluyó únicamente la instalación editable de CampaignLens AI. [pip-audit](https://github.com/pypa/pip-audit#usage) · [OSV](https://osv.dev/)

La primera pasada devolvió código 1. OSV entregó 12 entradas para seis avisos únicos, todos del instalador `pip 25.0.1`. Los requisitos de ejecución de `pyproject.toml` se conservaron. La corrección consistió en actualizar el instalador local a `pip 26.3.1` y exigir una versión corregida al preparar la matriz de CI.

| Aviso único | Primera versión corregida según el informe |
|---|---|
| [CVE-2025-8869](https://osv.dev/vulnerability/PYSEC-2026-1795) | 25.3 |
| [CVE-2026-1703](https://osv.dev/vulnerability/PYSEC-2026-1796) | 26.0 |
| [CVE-2026-3219](https://osv.dev/vulnerability/PYSEC-2026-2875) | 26.1 |
| [CVE-2026-6357](https://osv.dev/vulnerability/PYSEC-2026-2876) | 26.1 |
| [CVE-2026-8643](https://osv.dev/vulnerability/PYSEC-2026-196) | 26.1.2 |
| [CVE-2026-13346](https://osv.dev/vulnerability/PYSEC-2026-3721) | 26.2 |

La segunda pasada sobre los 56 paquetes devolvió código 0 y no encontró vulnerabilidades conocidas. La instalación editable y `python -m pip check` también finalizaron correctamente. La matriz parte de `pip>=26.2.2,<27`. [Versiones publicadas de pip](https://pypi.org/project/pip/)

## Riesgos residuales y alcance

- SQLGlot y DuckDB comparten el proceso de Streamlit. El límite de 256 MB cubre la memoria gestionada por DuckDB. La carga del CSV, su representación en memoria, la validación SQL y la entrega del resultado quedan fuera del plazo de ejecución. Una consulta puede recorrer todos los registros antes de devolver una salida limitada. [Guía de seguridad de DuckDB](https://duckdb.org/docs/2.0/operations_manual/securing_duckdb/overview)
- El límite de tamaño CSV se aplica por archivo. El navegador y Streamlit pueden haber almacenado ya el archivo antes de la validación. La decodificación y el análisis pueden usar más memoria que el tamaño en disco. No se midió el rendimiento con múltiples usuarios simultáneos.
- Los importes se siguen almacenando en `float64`. Los subnormales positivos representables se conservan. Los positivos por debajo del rango representable pueden redondearse a cero y las operaciones siguen sujetas al redondeo binario.
- Una pregunta introducida por el usuario llega a OpenAI. Conviene evitar datos sensibles incluso con `store=False`. El escaneo local por patrones cubre los archivos versionados de la revisión. El historial Git y los secretos o la configuración del repositorio remoto quedaron fuera del alcance.
- La auditoría de paquetes depende de los avisos publicados a la fecha y de las versiones del entorno medido. No cubre el sistema operativo ni demuestra la ausencia de vulnerabilidades desconocidas. El benchmark offline verifica la integración local con respuestas simuladas.

## Reproducción local

Desde un entorno virtual con Python 3.12 o 3.13 y desde la raíz del repositorio:

```bash
python -m pip install --upgrade "pip>=26.2.2,<27"
python -m pip install -e ".[dev]"
python -m pip check
python -m ruff check .
python -m pytest -q -W error --cov=campaignlens --cov=app --cov-branch --cov-report=term-missing
python -W error -m campaignlens.benchmark
```

En Windows, si el directorio temporal predeterminado falla, usar una ruta nueva y exclusiva dentro de la caché del proyecto. Pytest puede vaciar la ruta indicada en `--basetemp`.

```powershell
$pytestTemp = ".pytest_cache/f4-1-$([guid]::NewGuid().ToString('N'))"
python -m pytest -q -W error --basetemp $pytestTemp --cov=campaignlens --cov=app --cov-branch --cov-report=term-missing
```

Para repetir la auditoría en Windows, ejecutar con el entorno del proyecto activo y con acceso a PyPI y OSV.

```powershell
New-Item -ItemType Directory -Force .pytest_cache | Out-Null
python -m pip list --exclude-editable --format=json |
    ConvertFrom-Json |
    ForEach-Object { "$($_.name)==$($_.version)" } |
    Set-Content -Encoding ASCII .pytest_cache/f4-1-dependencies.txt
python -m venv .pytest_cache/f4-1-audit
& ./.pytest_cache/f4-1-audit/Scripts/python.exe -m pip install "pip-audit==2.10.1"
& ./.pytest_cache/f4-1-audit/Scripts/python.exe -m pip_audit -r .pytest_cache/f4-1-dependencies.txt --no-deps --disable-pip --strict --vulnerability-service osv --progress-spinner off
```

## GitHub Actions

El [workflow de CI](../.github/workflows/ci.yml) responde a `push` sobre `main` y `pull_request` con destino a `main`. Ejecuta dos trabajos independientes en Ubuntu con Python 3.12 y 3.13. Cada trabajo instala el extra `dev` desde `pyproject.toml`, muestra las incidencias de Ruff y publica en el log los resultados de Pytest con cobertura por módulo. Pytest se ejecuta aunque falle Ruff si la instalación terminó correctamente.

El token de GitHub solo tiene permiso de lectura del contenido y sus credenciales no se conservan en Git. Las acciones están fijadas a commits. El workflow deja `OPENAI_API_KEY` vacía y no invoca el benchmark live. [Guía de GitHub Actions para Python](https://docs.github.com/en/actions/tutorials/build-and-test-code/python)

La pull request #1 superó los dos trabajos de GitHub Actions en Ubuntu, con Python 3.12 y 3.13. En ambos pasaron Ruff y Pytest. La ejecución corresponde al commit `65903d5ca53ecfd44eb54d15aac9b844eb5edf91`. [PR #1](https://github.com/JaviHdezOlba/campaignlens-ai/pull/1) · [Ejecución de CI](https://github.com/JaviHdezOlba/campaignlens-ai/actions/runs/48860985324)
