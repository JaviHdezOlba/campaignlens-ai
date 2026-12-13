# CampaignLens AI · Especificación funcional y técnica

## 1. Objetivo y alcance

CampaignLens AI permite a responsables de campañas y analistas de marketing explorar el rendimiento publicitario desde un CSV. El dashboard agrega 14 KPI. Las consultas en español permiten desglosar resultados por fecha, campaña o canal y comprobar las cifras en la tabla y en el SQL propuesto.

Casos de uso habituales son comparar el CTR entre canales, calcular el CPL por campaña o revisar la evolución de la inversión. El análisis es descriptivo y opera sobre un único dataset activo. Quedan fuera las predicciones, inferencias causales, recomendaciones de presupuesto, ingestión de otros formatos e integraciones con plataformas publicitarias. El producto tampoco incorpora cuentas propias, historiales persistentes, agentes ni RAG.

## 2. Requisitos funcionales y criterios de aceptación

| Capacidad | Comportamiento verificable |
|---|---|
| Carga de datos | Se puede cargar el CSV sintético incluido o un CSV que cumpla el contrato. Un archivo inválido muestra el motivo del rechazo y el campo o registro afectado cuando es posible. |
| Contexto del dataset | Las cuatro vistas identifican el origen, el periodo y los recuentos de fechas, registros, campañas y canales. Cambiar de fuente o contenido borra los resultados y el borrador de la pregunta libre y restablece los filtros visibles de Comparar y Calidad. La navegación entre vistas conserva el conjunto activo y las selecciones de grupo y periodo. Retirar el CSV activo devuelve la sesión a la portada sin descarga. Retirar un CSV inactivo conserva el ejemplo elegido. |
| Portada | La inversión por canal y el ROAS proceden del CSV sintético incluido. Si falta la demo se mantiene disponible la carga de otro CSV. |
| Dashboard | Los 14 KPI se calculan sobre el conjunto activo. Los minigráficos resumen como máximo las últimas 14 fechas con datos y usan una escala propia por indicador. La inversión se visualiza por día o mes y por canal. En el gráfico mensual se marcan los meses cortados por las fechas del CSV. Los periodos sin registros quedan sin imputar. Las observaciones irregulares se dibujan como puntos. Si hay más de diez canales, el gráfico muestra los diez con mayor inversión y una tabla permite consultar el resto. |
| Comparación de grupos | Se eligen dos campañas o dos canales distintos. El periodo completo o los últimos 7, 30 o 90 días naturales se acotan al intervalo del CSV y terminan en su última fecha. Se indican los días en común y los exclusivos de cada grupo. Si faltan grupos o fechas comunes, la interfaz explica cómo cambiar la selección y omite la tabla. |
| Diferencias | Los 14 KPI se recalculan con todas las filas de cada grupo en las fechas compartidas. B − A se calcula sin redondeo previo, en puntos porcentuales para las tasas. Una base indefinida da `N/D`. Los filtros de comparación se limitan a esta vista. |
| Comparación de periodos | El CSV completo, un canal o una campaña se analizan en dos intervalos contiguos de 7, 30 o 90 días naturales. B termina en la última fecha del archivo. Cada tramo muestra su rango, las posiciones con registros y los totales observados. Se requieren dos intervalos completos dentro del rango del archivo y al menos una fecha con registros en cada uno para mostrar la tabla. |
| Cobertura de los periodos | Solo se calculan diferencias si los conjuntos de posiciones diarias observadas dentro de ambos intervalos coinciden. En caso contrario, se muestran los KPI individuales con una explicación y un guion en B − A. Si las posiciones coinciden, se avisa de los días en que cambia el conjunto de parejas de campaña y canal. La ausencia de una base numérica se indica con `N/D`. |
| Informe ejecutivo | Resumen y las comparaciones con resultados permiten descargar un HTML autónomo con 14 KPI, fórmulas, unidades, origen, fechas y cobertura. Una lectura determinista resume las cifras interpretables. Se avisa de repeticiones y problemas de medición del CSV completo. Se incluyen los nombres seleccionados, se omiten las filas y el nombre del archivo original. Cambiar de selección actualiza el contenido, y una comparación sin tabla retira el botón. |
| Cobertura temporal | Calidad permite revisar todo el CSV, una campaña o un canal con los mismos intervalos que Comparar. Cada día pertenece a una sola categoría según tenga registros de la selección, solo de otros grupos o de ningún grupo. Una fila con valores cero cuenta como observación. Si el periodo abarca varios años, cambiar el año solo afecta al calendario y al detalle diario. |
| Revisión de registros | Se cuenta cada copia posterior a la primera coincidencia en las nueve columnas validadas. Una fila con una o ambas alertas de medición suma una unidad en ese recuento y puede ser también una repetición. La tabla identifica los registros desde 1 tras la cabecera y la primera coincidencia. El cambio de grupo o periodo vuelve a la primera página de hasta 200 filas. |
| Indicadores sin valor | Para una selección con registros se identifican los KPI indefinidos sobre sus totales y los denominadores que suman cero. Si la selección está vacía se explica cómo cambiarla. El diagnóstico conserva todas las filas y solo afecta a Calidad. |
| Consultas preparadas | Sin clave del servidor la pestaña **Consultas** ofrece cinco preguntas. Pulsar **Ver resultado** ejecuta SQL predefinido en DuckDB sin solicitar generación. Cambiar la selección descarta el resultado anterior. Se puede inspeccionar la consulta y los valores originales. Las consultas de máximo devuelven un grupo, con desempate por nombre. Los rankings de ratios omiten las bases nulas o a cero y los resultados no finitos. |
| Consulta en español | En la pestaña **Consultas con IA** de la instancia habilitada se puede seleccionar un ejemplo o redactar una pregunta y enviarla explícitamente. Elegir un ejemplo prepara el texto. Sin clave del servidor, los controles de IA se deshabilitan y el dashboard sigue disponible. |
| Resultado verificable | Las consultas con filas muestran una tabla y el SQL de partida, identificado como generado o predefinido. Los valores originales de DuckDB se pueden consultar. Se muestra un gráfico si el resultado tiene una forma compatible y una explicación determinista si la estructura permite establecerla. Si el CSV empieza o termina a mitad de mes, se identifican los meses parciales presentes en la columna mensual del resultado, incluso cuando hay una sola fila. |
| Sesión | La app vincula el último resultado a la pregunta enviada y al identificador de la fuente, que incluye el tipo de origen y el SHA-256 del CSV. Un resultado queda oculto mientras la pregunta visible sea distinta. |
| Errores de consulta | Los casos fuera de alcance, fallos del proveedor, consultas rechazadas, fallos de ejecución y resultados vacíos muestran mensajes de estado. La aplicación no muestra cifras que no haya calculado. |

## 3. Modelo de datos

El CSV acepta hasta **10 MiB**. Debe estar codificado en UTF-8, con cabecera única, delimitador coma y punto decimal. Cada fila representa una observación de campaña y canal en una fecha. Las columnas adicionales se descartan. Se rechazan los caracteres nulos y los importes que se salgan del rango finito de `float64` o pierdan un valor no nulo al convertirse en cero. [Esquema en código](../src/campaignlens/schema.py)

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

El [ejemplo con avisos](examples/quality-review.csv) contiene ocho registros sintéticos del 1 al 7 de marzo de 2026. **Social** tiene datos tres días y **Search** otros tres. El 3 de marzo carece de registros. El 4 de marzo sí hay una fila con valores cero. Los registros 3 y 4 activan ambos avisos de medición y el 4 repite el 3. La inversión total sigue siendo de 290,70 €. Si hay un archivo cargado se puede recuperar desde **Gestionar datos** tras explorar un ejemplo.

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

El modo de preguntas preparadas resuelve una selección de la biblioteca mediante SQL fijo y entra directamente en el paso 3. La consulta libre sigue el flujo completo.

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
| Entornos | La instancia pública sigue la rama `main` y ofrece el resumen, las comparaciones, los informes, la revisión de calidad, la carga de CSV y cinco consultas preparadas. La consulta libre con IA está deshabilitada en la instancia pública. La privada sigue `deploy/evaluacion`, requiere acceso por invitación y habilita la IA con credenciales y controles de gasto gestionados en el servidor. |

El plazo de ejecución cubre el motor. La carga, la validación y la llamada al proveedor quedan fuera de ese plazo. El límite de salida acota las filas devueltas y una consulta puede recorrer todos los registros para obtenerlas. Los controles de DuckDB operan dentro del proceso de Streamlit y el ajuste de memoria abarca la memoria gestionada por DuckDB. Para aislamiento fuerte se requieren procesos separados y límites externos. [Validador](../src/campaignlens/sql_validator.py) · [Configuración del ejecutor](../src/campaignlens/db.py) · [Auditoría de seguridad](F4_1_QUALITY_SECURITY.md) · [Despliegue](F5_DEPLOYMENT.md)

## 7. Validación técnica

- **Datos y cálculo.** Las pruebas cubren la carga de demo y CSV válidos, el rechazo de entradas inválidas y las fórmulas con valores esperados explícitos, incluido el caso de denominador cero.
- **Cambios de fuente y casos límite.** Las [pruebas de sesión, gráficos e informes](../tests/test_workspace_edges.py) comprueban la retirada de archivos, los borradores, los meses parciales, el redondeo, las etiquetas y los cambios de composición.
- **Calidad.** Las [pruebas de diagnóstico](../tests/test_quality.py) comprueban fechas sin registros, datos a cero, años bisiestos, coincidencias, avisos simultáneos, indicadores indefinidos, filtros, paginación y cambios de fuente sin llamadas al proveedor.
- **Periodos e informes.** Las [pruebas de comparación temporal y descarga](../tests/test_period_reports.py) verifican límites, años bisiestos, frecuencias de observación, grupos vacíos, bases nulas, cobertura desigual con el mismo número de registros diarios, navegación, cambio de fuente y contenido del HTML.
- **Comparación y biblioteca.** Las [pruebas del explorador](../tests/test_explorer.py) cubren fechas exclusivas, intervalos sin intersección, cambios de grupo y de CSV, ratios de sumas, diferencias, cinco consultas fijas y ausencia de llamadas al proveedor en modo sin clave.
- **Flujo SQL.** Las pruebas inyectan respuestas estructuradas simuladas, comprueban el rechazo de operaciones fuera de la política y contrastan la ejecución sobre fixtures controlados. La interfaz se verifica con la IA disponible y deshabilitada.
- **Regresión.** La CI ejecuta Ruff y Pytest con advertencias tratadas como errores en Python 3.12 y 3.13. Se puede reproducir desde la raíz con los comandos del [README](../README.md#evaluación-reproducible).
- **Validación experimental.** El benchmark congelado usa 20 casos y 840 registros sintéticos. Compara los resultados con un oráculo independiente de Pandas y separa el modo con respuestas simuladas de la ejecución real. Los resultados se interpretan dentro de ese protocolo y dataset. [Metodología](F4_EVALUATION.md) · [Resultados auditados](F4_RESULTS.md)

## 8. Limitaciones

El análisis se limita al contrato CSV, la calidad de la fuente y el alcance de la política SQL. Los importes se almacenan en `float64` y pueden presentar redondeo binario. El resultado depende de la interpretación del modelo y de la disponibilidad del proveedor cuando se habilita la IA. La aplicación informa de los fallos y mantiene el dashboard disponible. La estimación experimental se realizó sobre un conjunto sintético fijo, sin medir la generalización ni el rendimiento bajo carga.
