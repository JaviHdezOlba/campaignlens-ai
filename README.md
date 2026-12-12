# CampaignLens AI

**Plataforma de analítica de campañas digitales impulsada por IA**

Convierte un CSV de campañas en un panel de rendimiento con **14 KPI**. Compara inversión, impresiones y conversiones entre campañas, canales y periodos, y formula preguntas en español. Los resultados se calculan sobre el conjunto activo y se pueden comprobar en la tabla y en el SQL propuesto.

**Tecnologías principales** · Python, Streamlit, Pandas, Plotly, OpenAI Responses API, SQLGlot y DuckDB. [Funcionalidades](#funcionalidades) · [Especificación del producto](docs/SPEC.md) · [Arquitectura](docs/ARCHITECTURE.md)

| Recurso | Acceso |
|---|---|
| Demo pública · rama `main` | Explora la demo sintética, consulta los KPI o carga un CSV. Las consultas con IA están deshabilitadas. [Abrir demo pública](https://campaignlens-ai.streamlit.app/) |
| Demo privada con IA · rama `deploy/evaluacion` | Acceso por invitación en Streamlit Community Cloud. La instancia permite consultas reales con OpenAI. [Abrir demo privada](https://campaignlens-ai-evaluacion.streamlit.app/) |
| Código fuente | [Repositorio público en GitHub](https://github.com/JaviHdezOlba/campaignlens-ai) |

## La aplicación en uso

![Dashboard de CampaignLens AI con los 14 KPI y los gráficos de inversión temporal y por canal](docs/assets/dashboard-demo.webp)

*Captura local del dashboard con los 840 registros de la demo sintética.*

![Consulta sobre la campaña con mayor inversión, resultado Brand - Search en la tabla y desplegable de SQL generado](docs/assets/consulta-ia-simulada.webp)

*Captura de una ejecución local de la aplicación con proveedor simulado. DuckDB calcula la respuesta sobre el CSV de demostración.*

## Funcionalidades

Los datos de campaña suelen llegar como filas por fecha, canal y campaña. CampaignLens AI reúne las métricas en una vista común y permite formular preguntas como «¿Qué canal tiene mejor CTR?» o «¿Cuánto se invirtió en enero de 2026?». El usuario puede contrastar la respuesta con el cálculo y los datos del conjunto activo.

- **Explorar y validar datos.** Usa la demo sintética reproducible o carga un CSV de hasta 10 MiB. La vista identifica el origen, el periodo y el número de registros, campañas y canales.
- **Leer el rendimiento.** Consulta 14 KPI, la inversión diaria o mensual y el reparto por canal. La vista mensual indica los meses cortados por las fechas del CSV.
- **Preguntar en español.** Elige un ejemplo o redacta tu pregunta. La app muestra una tabla y el SQL en un desplegable, además de un gráfico y una explicación determinista cuando el resultado lo permite. Puedes consultar los valores originales de DuckDB.

## Arquitectura y tecnologías

Streamlit gestiona la interfaz y la sesión. El CSV validado alimenta el dashboard de Pandas y Plotly. En las consultas con IA, OpenAI propone SQL estructurado. SQLGlot lo valida y DuckDB ejecuta el SQL validado en memoria. [Diagrama, flujo de datos y tratamiento de errores](docs/ARCHITECTURE.md)

| Tecnología | Decisión |
|---|---|
| Python 3.12 y Streamlit | Un solo proceso de aplicación y una interfaz web reproducible. La CI comprueba también Python 3.13. |
| Pandas y Plotly | Agregaciones deterministas y visualizaciones interactivas sobre los datos existentes. |
| OpenAI Responses API y Pydantic | Propuesta SQL con respuesta estructurada y validación del contrato. |
| SQLGlot y DuckDB | Política de lectura validada sobre el árbol sintáctico y ejecución analítica en memoria. |
| Pytest, Ruff y GitHub Actions | Regresión automatizada y análisis estático sin credenciales del proveedor. |

## Instalación y ejecución local

Clona el repositorio y ejecuta los comandos desde su raíz con **Python 3.12**.

```bash
git clone https://github.com/JaviHdezOlba/campaignlens-ai.git
cd campaignlens-ai
python -m venv .venv
```

Activa el entorno con `.venv\Scripts\Activate.ps1` en Windows PowerShell o con `source .venv/bin/activate` en macOS/Linux. En Windows, `py -3.12 -m venv .venv` selecciona la versión explícitamente.

```bash
python -m pip install -r requirements.txt
python -m pip check
python -m streamlit run app.py
```

Abre la dirección que muestra Streamlit y pulsa **Explorar la demostración** o **Gestionar datos**. `requirements.txt` instala el paquete editable y sus dependencias de producción declaradas en [`pyproject.toml`](pyproject.toml). El dashboard funciona sin `OPENAI_API_KEY`. Para desarrollo, instala `python -m pip install -e ".[dev]"`. [Variables de configuración](.env.example) · [Guía de despliegue y secretos](docs/F5_DEPLOYMENT.md)

## Contrato CSV y KPI

Usa UTF-8, cabecera, separador coma y punto decimal. Cada fila representa una observación por fecha, campaña y canal. Las nueve columnas son obligatorias. Las adicionales se descartan. [CSV sintético de ejemplo](data/demo_campaigns.csv)

| Campos | Tipo y significado |
|---|---|
| `date` | Fecha ISO `YYYY-MM-DD` |
| `campaign`, `channel` | Texto no vacío |
| `impressions`, `clicks`, `leads`, `conversions` | Enteros no negativos en rango `int64` |
| `spend`, `revenue` | Importes finitos no negativos en euros |

Los datos obligatorios inválidos impiden la carga. Si se registran más clics que impresiones o más conversiones que leads, la interfaz señala la inconsistencia. Los importes se almacenan en `float64`.

| Indicador | Cálculo sobre el conjunto activo |
|---|---|
| Impresiones, clics, inversión, leads, conversiones e ingresos | Suma de cada columna correspondiente |
| CTR | Σ clics / Σ impresiones |
| CPC | Σ inversión / Σ clics |
| CPM | 1.000 × Σ inversión / Σ impresiones |
| CPL | Σ inversión / Σ leads |
| CPA | Σ inversión / Σ conversiones |
| Tasa clic a lead | Σ leads / Σ clics |
| Tasa lead a conversión | Σ conversiones / Σ leads |
| ROAS | Σ ingresos / Σ inversión |

Los ratios con denominador cero o resultado no finito se muestran como `N/D`. Usa `python scripts_generate_demo.py` para regenerar el CSV sintético con semilla 2026. [Implementación de los KPI](src/campaignlens/metrics.py)

## Consultas en lenguaje natural

1. Selecciona la demo o carga un CSV y entra en **Consultas con IA** en una instancia habilitada.
2. Escribe una pregunta de hasta 500 caracteres y pulsa **Ejecutar consulta**. Elegir un ejemplo solo rellena el campo.
3. Revisa la explicación, la tabla, el gráfico si procede y **SQL generado**. El resultado se vincula a la pregunta enviada y al CSV activo. Si cambia el dataset, el resultado se limpia.

Con la demo, «¿Qué campaña tiene mayor inversión?» devuelve **Brand - Search**, con **59.450,79 €**. El proveedor puede devolver una respuesta fuera de alcance. Las consultas rechazadas por la política SQL y los fallos del proveedor o del motor se comunican en la interfaz. [Consultas SQL de referencia](src/campaignlens/demo_queries.py)

## Seguridad y privacidad

- Solo se acepta un `SELECT` sobre `campaigns`, con columnas, funciones y operaciones permitidas. Se bloquean escrituras, acceso externo, `JOIN`, subconsultas y CTE. El SQL está limitado a 8.192 caracteres y la salida, a 1.000 filas.
- Cada consulta se ejecuta en una conexión nueva de DuckDB en memoria. La ejecución tiene un plazo nativo de cinco segundos, con el acceso externo, las extensiones automáticas y el volcado a disco desactivados.
- Streamlit procesa los CSV y calcula los resultados en el servidor, remoto en Community Cloud. OpenAI recibe la pregunta, el esquema y las instrucciones estáticas. Las filas del CSV y los resultados de DuckDB se excluyen de la solicitud, que usa `store=false`. Usa datos sintéticos y evita incluir información sensible en las preguntas.
- La clave se configura en el servidor de la demo privada, con acceso por invitación y controles de gasto. Consulta el [anexo de arquitectura](docs/ARCHITECTURE.md#datos-errores-y-límites-de-aislamiento) y la [auditoría de seguridad](docs/F4_1_QUALITY_SECURITY.md).

## Evaluación reproducible

El benchmark F4 fijó **20 preguntas** sobre los 840 registros sintéticos. Evalúa **16 consultas analíticas** frente a un oráculo independiente de Pandas y **4 preguntas fuera de alcance**. El comparador comprueba resultados, dimensiones, unidades y orden cuando se requiere.

| Ejecución real del 11/12/2026 · `gpt-6.2-sol` | Resultado |
|---|---:|
| Éxito global | **20/20** |
| Consultas analíticas correctas · SQL válido · ejecuciones satisfactorias | 16/16 en cada medida |
| Analíticas incluidas en el prompt · resto de analíticas | 3/3 · 13/13 |
| Rechazo correcto fuera de alcance | 4/4 |
| Latencia media · P95 | 1,563 s · 1,955 s |
| Tokens de entrada · salida | 15.811 · 1.057 |
| Coste total estimado en esa ejecución | 0,042192 USD |

El **100 %** se limita a estas 20 preguntas y al CSV congelado. La precisión general del modelo queda sin estimar. La ejecución auditada corresponde al commit [`367f1f8`](https://github.com/JaviHdezOlba/campaignlens-ai/commit/367f1f8b2393e8a0ccf512cd9d7d0966525df824). El informe contiene los SHA-256 del CSV normalizado a LF, el prompt y la evidencia. [Metodología](docs/F4_EVALUATION.md) · [Resultados, hashes y desglose de coste](docs/F4_RESULTS.md#identificación-de-la-ejecución) · [Evidencia JSON](docs/evidence/f4_live_2026-12-11.json)

La [integración continua](https://github.com/JaviHdezOlba/campaignlens-ai/actions/workflows/ci.yml) ejecuta Ruff y Pytest con Python 3.12 y 3.13. El registro de Pytest muestra las pruebas superadas y la cobertura de sentencias y ramas de cada revisión. F4 mide por separado el acierto del modelo en las preguntas del protocolo.

Para repetir las comprobaciones sin llamar a OpenAI, instala el extra `dev` y ejecuta estos comandos desde la raíz del clon Git.

```bash
python -m ruff check .
python -m pytest -q -W error --cov=campaignlens --cov=app --cov-branch --cov-report=term-missing
python -m campaignlens.benchmark
```

El último comando usa un proveedor simulado y guarda el informe en `benchmark-results/offline/`. El evaluador requiere Git y un clon con un commit identificable para registrar la procedencia del código. Una descarga ZIP carece de esos metadatos. [Instalación desde un clon](#instalación-y-ejecución-local) · [Validación histórica de F5A](docs/F5_DEPLOYMENT.md#7-validación-de-f5a)

## Despliegue público y privado

Ambas instancias usan Streamlit Community Cloud, Python 3.12 y `app.py`. La demo pública sigue `main`. La privada sigue `deploy/evaluacion` y se actualiza al publicar cambios en esa rama. El manual explica cómo comprobar el acceso de usuarios invitados, actualizar cada rama, revisar secretos y verificar disponibilidad. [Manual de despliegue](docs/F5_DEPLOYMENT.md)

## Limitaciones

- El análisis es descriptivo y requiere un CSV canónico. La demo y el benchmark usan datos sintéticos. Las predicciones, inferencias causales y datos externos quedan fuera del alcance.
- La generación puede producir SQL inválido o preguntas fuera de alcance. La interfaz muestra gráficos solo para formas de resultado compatibles. La tabla permite comprobar los valores originales.
- DuckDB y el resto de la aplicación comparten proceso. El ajuste de memoria de DuckDB y el límite de filas restringen partes del trabajo. El producto está diseñado para demostración y evaluación con datos sintéticos. [Riesgos residuales](docs/F4_1_QUALITY_SECURITY.md#riesgos-residuales-y-alcance)

## Estructura del repositorio

```text
app.py                    Interfaz Streamlit y coordinación de la sesión
.streamlit/               Configuración de Streamlit y estilos
src/campaignlens/         Carga, KPI, IA, validación SQL, ejecución y presentación
data/                     CSV sintético y casos congelados del benchmark
tests/                    Pruebas automatizadas
docs/                     Arquitectura, calidad, diseño, despliegue y evidencia F4
requirements.txt          Instalación de producción
pyproject.toml            Paquete, dependencias y configuración de herramientas
scripts_generate_demo.py  Generador de la demo
```
