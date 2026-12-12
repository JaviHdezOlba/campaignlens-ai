# CampaignLens AI · Especificación funcional y técnica

## 1. Objetivo y alcance

CampaignLens AI permite a responsables de campañas y analistas de marketing explorar el rendimiento publicitario desde un CSV. El dashboard agrega 14 KPI. Las consultas en español permiten desglosar resultados por fecha, campaña o canal y comprobar las cifras en la tabla y en el SQL propuesto.

Casos de uso habituales son comparar el CTR entre canales, calcular el CPL por campaña o revisar la evolución de la inversión. El análisis es descriptivo y opera sobre un único dataset activo. Quedan fuera las predicciones, inferencias causales, recomendaciones de presupuesto, ingestión de otros formatos e integraciones con plataformas publicitarias. El producto tampoco incorpora cuentas propias, historiales persistentes, agentes ni RAG.

## 2. Requisitos funcionales y criterios de aceptación

| Capacidad | Comportamiento verificable |
|---|---|
| Carga de datos | Se puede cargar el CSV sintético incluido o un CSV que cumpla el contrato. Un archivo inválido muestra el motivo del rechazo y el campo o registro afectado cuando es posible. |
| Contexto del dataset | Las vistas de resumen y consultas identifican el origen, el periodo y los recuentos de registros, campañas y canales. Cambiar de dataset limpia el último resultado. La navegación conserva el dataset seleccionado. |
| Dashboard | Los 14 KPI se calculan sobre el conjunto activo. La inversión se visualiza por día o mes y por canal. En el gráfico mensual se marcan los meses cortados por las fechas del CSV. Los periodos sin registros quedan sin imputar. |
| Consulta en español | En la instancia con IA, se puede seleccionar un ejemplo o redactar una pregunta y enviarla explícitamente. Elegir un ejemplo prepara el texto. Sin clave del servidor, los controles de IA se deshabilitan y el dashboard sigue disponible. |
| Resultado verificable | Una consulta válida muestra una tabla y el SQL propuesto. Los valores originales de DuckDB se pueden consultar. Se muestra un gráfico si el resultado tiene una forma compatible y una explicación determinista si la estructura permite establecerla. Cuando el último mes devuelto en una serie mensual coincide con el mes de corte del CSV y este termina antes del cierre del mes, el informe indica esa cobertura. |
| Sesión | La app vincula el último resultado a la pregunta enviada y al identificador de la fuente, que incluye el tipo de origen y el SHA-256 del CSV. Un resultado queda oculto mientras la pregunta visible sea distinta. |
| Errores de consulta | Los casos fuera de alcance, fallos del proveedor, consultas rechazadas, fallos de ejecución y resultados vacíos muestran mensajes de estado. La aplicación no muestra cifras que no haya calculado. |

## 3. Modelo de datos

El CSV acepta hasta **10 MiB**. Debe estar codificado en UTF-8, con cabecera única, delimitador coma y punto decimal. Cada fila representa una observación de campaña y canal en una fecha. Las columnas adicionales se descartan. [Esquema en código](../src/campaignlens/schema.py)

| Campo | Tipo en el dataset validado | Significado |
|---|---|---|
| `date` | Fecha `YYYY-MM-DD` convertida a `datetime64` | Día de observación |
| `campaign` | Texto no vacío | Nombre de la campaña |
| `channel` | Texto no vacío | Canal publicitario |
| `impressions` | Entero no negativo en rango `int64` | Impresiones |
| `clicks` | Entero no negativo en rango `int64` | Clics |
| `spend` | `float64`, finito y no negativo | Inversión en EUR |
| `leads` | Entero no negativo en rango `int64` | Leads registrados |
| `conversions` | Entero no negativo en rango `int64` | Conversiones registradas |
| `revenue` | `float64`, finito y no negativo | Ingresos atribuidos en EUR |

La validación rechaza archivos vacíos, cabeceras repetidas, columnas obligatorias ausentes y registros inválidos. Rechaza también importes acumulados que desborden la representación. Las condiciones `clicks > impressions` y `conversions > leads` generan avisos de calidad. La demo contiene 840 registros sintéticos generados con semilla 2026. [Validación de datos](../src/campaignlens/data_loader.py) · [CSV de demostración](../data/demo_campaigns.csv)

## 4. Definiciones de KPI

Los seis totales y ocho ratios se calculan sobre el dataset activo. Para una consulta por grupo se aplica la misma definición al conjunto de filas correspondiente. Cada ratio es un cociente de sumas. Los denominadores cero y los ratios no finitos se representan como `None` en el dashboard y se muestran como `N/D`. Para SQL generado se pide `NULLIF(SUM(denominador), 0)`.

| Indicador | Fórmula | Unidad |
|---|---|---|
| Impresiones | Σ `impressions` | Impresiones |
| Clics | Σ `clicks` | Clics |
| Inversión | Σ `spend` | EUR |
| Leads | Σ `leads` | Leads |
| Conversiones | Σ `conversions` | Conversiones |
| Ingresos | Σ `revenue` | EUR |
| CTR | Σ `clicks` / Σ `impressions` | % |
| CPC | Σ `spend` / Σ `clicks` | EUR/clic |
| CPM | 1.000 × Σ `spend` / Σ `impressions` | EUR/mil impresiones |
| CPL | Σ `spend` / Σ `leads` | EUR/lead |
| CPA | Σ `spend` / Σ `conversions` | EUR/conversión |
| Tasa clic a lead | Σ `leads` / Σ `clicks` | % |
| Tasa lead a conversión | Σ `conversions` / Σ `leads` | % |
| ROAS | Σ `revenue` / Σ `spend` | Veces (`x`) |

Las fórmulas de porcentajes producen fracciones. La presentación en español aplica la unidad cuando la expresión SQL la establece y conserva acceso a los valores originales. [Implementación de métricas](../src/campaignlens/metrics.py) · [Presentación de resultados](../src/campaignlens/presentation.py)

## 5. Arquitectura y contratos de consulta

El producto es un monolito modular de Python. `app.py` gestiona la interfaz y la sesión en Streamlit. Los módulos de `src/campaignlens/` se encargan de la carga CSV, los cálculos con Pandas, los gráficos Plotly, la integración con OpenAI y la ejecución SQL. El flujo y las fronteras entre componentes se detallan en el [anexo de arquitectura](ARCHITECTURE.md).

1. La app acepta una pregunta de hasta 500 caracteres. OpenAI Responses recibe la pregunta y las instrucciones estáticas de SQL, incluidos el esquema de `campaigns`, las definiciones de métricas y los ejemplos. La petición usa `store=false`. `OPENAI_MODEL` es configurable y el valor por defecto es `gpt-6.2-sol`.
2. Structured Outputs y Pydantic comprueban que el resultado contiene `status`, `sql` y `reason`. Con `status=sql`, se exige una consulta no vacía y un motivo nulo. Con `status=out_of_scope`, el SQL es nulo y se requiere un motivo.
3. SQLGlot analiza la propuesta en dialecto DuckDB, valida el árbol sintáctico, aplica un límite de salida y regenera el SQL. DuckDB confirma que reconoce un único `SELECT` antes de ejecutarlo en una conexión nueva en memoria con las columnas canónicas registradas como `campaigns`.
4. La tabla y los gráficos se construyen a partir del resultado de DuckDB. La explicación es determinista. El desplegable de SQL muestra la propuesta original para inspección.

## 6. Seguridad, privacidad y disponibilidad

| Control | Requisito |
|---|---|
| Política SQL | Un único `SELECT` de hasta 8.192 caracteres sobre `campaigns`, con columnas y operaciones permitidas. Se aceptan filtros, agregaciones, ordenación y tipos y funciones seleccionados. El comodín solo se admite en `COUNT(*)`. Se bloquean escrituras, acceso externo, `JOIN`, subconsultas, CTE y operaciones ajenas a la política. |
| Ejecución | La salida se limita a 1.000 filas. DuckDB usa un hilo, un ajuste de memoria de 256 MB y un plazo nativo de cinco segundos de ejecución. Se deshabilitan el acceso externo, la instalación y la carga automática de extensiones, el volcado temporal a disco y los escaneos de sustitución de Python. |
| Datos y credenciales | El servidor de Streamlit recibe y valida los CSV. Las filas del CSV y los resultados de DuckDB se excluyen deliberadamente de las solicitudes a OpenAI. Las claves se leen del entorno del servidor. El código y los archivos versionados se mantienen libres de secretos y datos sensibles. Las comprobaciones automatizadas usan datos sintéticos y un proveedor simulado. |
| Entornos | La instancia pública sigue la rama `main` y ofrece dashboard y carga CSV con IA deshabilitada. La privada sigue `deploy/evaluacion`, requiere acceso por invitación y habilita la IA con credenciales y controles de gasto gestionados en el servidor. |

El plazo de ejecución cubre el motor. La carga, la validación y la llamada al proveedor quedan fuera de ese plazo. El límite de salida acota las filas devueltas y una consulta puede recorrer todos los registros para obtenerlas. Los controles de DuckDB operan dentro del proceso de Streamlit y el ajuste de memoria abarca la memoria gestionada por DuckDB. Para aislamiento fuerte se requieren procesos separados y límites externos. [Validador](../src/campaignlens/sql_validator.py) · [Configuración del ejecutor](../src/campaignlens/db.py) · [Auditoría de seguridad](F4_1_QUALITY_SECURITY.md) · [Despliegue](F5_DEPLOYMENT.md)

## 7. Validación técnica

- **Datos y cálculo.** Las pruebas cubren la carga de demo y CSV válidos, el rechazo de entradas inválidas y las fórmulas con valores esperados explícitos, incluido el caso de denominador cero.
- **Flujo SQL.** Las pruebas inyectan respuestas estructuradas simuladas, comprueban el rechazo de operaciones fuera de la política y contrastan la ejecución sobre fixtures controlados. La interfaz se verifica con la IA disponible y deshabilitada.
- **Regresión.** La CI ejecuta Ruff y Pytest con advertencias tratadas como errores en Python 3.12 y 3.13. Se puede reproducir desde la raíz con los comandos del [README](../README.md#evaluación-reproducible).
- **Validación experimental.** El benchmark congelado usa 20 casos y 840 registros sintéticos. Compara los resultados con un oráculo independiente de Pandas y separa el modo con respuestas simuladas de la ejecución real. Los resultados se interpretan dentro de ese protocolo y dataset. [Metodología](F4_EVALUATION.md) · [Resultados auditados](F4_RESULTS.md)

## 8. Limitaciones

El análisis se limita al contrato CSV, la calidad de la fuente y el alcance de la política SQL. Los importes se almacenan en `float64` y pueden presentar redondeo binario. El resultado depende de la interpretación del modelo y de la disponibilidad del proveedor cuando se habilita la IA. La aplicación informa de los fallos y mantiene el dashboard disponible. La estimación experimental se realizó sobre un conjunto sintético fijo, sin medir la generalización ni el rendimiento bajo carga.
