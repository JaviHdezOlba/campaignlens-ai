# Arquitectura de CampaignLens AI

La aplicación es un monolito Python. Streamlit gestiona la interfaz y la sesión. Pandas y DuckDB procesan los datos en el servidor de Streamlit. OpenAI interviene únicamente en la propuesta de SQL tras un envío explícito, cuando el despliegue tiene habilitadas las consultas con IA.

```mermaid
flowchart TD
    Browser["Navegador"]
    Provider["OpenAI Responses API"]
    subgraph Server["Servidor Streamlit"]
        UI["Interfaz y sesión"]
        Load["Demo, ejemplo con avisos o CSV cargado<br/>Carga y validación"]
        Frame["DataFrame de Pandas validado"]
        KPIs["Resumen<br/>14 KPI y gráficos de inversión"]
        Pair["Comparación<br/>Grupos o periodos contiguos"]
        Brief["Informe ejecutivo HTML<br/>14 indicadores agregados"]
        Quality["Calidad<br/>Calendario, coincidencias y avisos"]
        Prepared["Biblioteca de cinco consultas<br/>SQL fijo sin proveedor"]
        Client["Cliente Responses<br/>Structured Outputs y Pydantic"]
        Guard["SQLGlot<br/>Valida y regenera el SELECT"]
        Engine["DuckDB en memoria<br/>Ejecuta sobre campaigns"]
        Report["Formato y explicación deterministas<br/>Tabla, gráfico opcional y SQL visible"]
        UI --> Load --> Frame --> KPIs
        Frame --> Pair
        KPIs --> Brief
        Pair -->|Si hay resultados| Brief
        Brief -->|Descarga| UI
        Frame --> Quality
        UI -->|Alcance y periodo| Quality
        UI -->|Grupos y periodo| Pair
        UI -->|Sin clave, selección enviada| Prepared --> Guard
        UI -->|Con clave, pregunta enviada| Client
        Client -->|SQL propuesto| Guard --> Engine
        Frame -->|Columnas canónicas| Engine
        Engine -->|Filas y columnas| Report
    end
    Browser <-->|CSV y acciones / vistas y resultados| UI
    Client -->|Pregunta, esquema e instrucciones| Provider
    Provider -->|Propuesta estructurada| Client
```

## Del CSV al dashboard

1. `app.py` selecciona la demo, el [ejemplo con avisos](examples/quality-review.csv) o el CSV cargado. `data_loader.py` valida el límite de 10 MiB, el formato UTF-8, la cabecera y los tipos y rangos de las nueve columnas canónicas. Las columnas adicionales se descartan. Las inconsistencias `clicks > impressions` y `conversions > leads` se señalan en la interfaz.
2. `metrics.py` calcula seis totales y ocho ratios de sumas sobre el DataFrame validado. Los ratios con denominador cero o resultado no finito se muestran como `N/D`. `charts.py` construye la evolución de inversión diaria o mensual y el reparto por canal a partir de los datos. La vista mensual indica los meses cortados por el rango del CSV y conserva los importes observados. Las series con intervalos irregulares se muestran con puntos. La vista por canal ordena por inversión y, en caso de empate, por nombre. A partir de once canales, la vista incluye una tabla completa junto al gráfico de los diez primeros. [Contrato y definiciones de los KPI](../README.md#contrato-csv-y-kpi)
3. La portada de `sample_preview.py` obtiene el reparto de inversión y el ROAS del mismo CSV sintético que carga la demo. `workspace.py` calcula los totales del conjunto activo y agrupa por fecha las últimas 14 observaciones temporales distintas para los minigráficos.

## Comparación entre grupos

`comparison_view.py` presenta los grupos ordenados por inversión total. En caso de empate, conserva el orden alfabético. Al cambiar de dimensión se reinician los dos selectores y se conserva la ventana. Cambiar de archivo restablece la dimensión, los grupos y el periodo.

El módulo `periods.py` calcula los límites inclusivos de los intervalos que usan `comparison.py` y `quality.py`. Su fecha final es la última del CSV. La fecha inicial es la mayor entre la primera del CSV y el inicio de la ventana de 7, 30 o 90 días. La opción de periodo completo usa todo el rango del archivo.

El cálculo intersecta las fechas distintas de A y B y conserva todas las filas de cada grupo en esa intersección. Se evita multiplicar observaciones cuando una fecha tiene varias campañas por canal. Cada grupo pasa por `calculate_kpis` de forma independiente. La tabla muestra A, B y la diferencia B − A. Las tasas se restan antes de convertir la diferencia a puntos porcentuales. Si falta una de las bases, la diferencia se muestra como `N/D`. La comparación se calcula en Pandas y mantiene intactos los datos que reciben el resumen y las consultas.

## Periodos consecutivos

`compare_periods` calcula dos intervalos cerrados de igual duración. Para una duración de N días y una fecha máxima D, el intervalo B va de D − N + 1 a D, y A de D − 2N + 1 a D − N. Se comprueba antes de restar las fechas que el archivo cubra al menos 2N días naturales. El filtro por campaña o canal se aplica después de fijar la referencia temporal.

En cada tramo se conservan todas las filas seleccionadas y se calcula la distancia en días entre cada fecha observada y el inicio de su intervalo. Las dos series de posiciones deben coincidir para habilitar las diferencias. Esta regla evita restar agregados con distintos patrones de observación. No exige que estén presentes todos los días ni corrige efectos de calendario como el día de la semana. Una fila con recuentos cero sí acredita presencia. Cuando coinciden las posiciones, se comparan los conjuntos de parejas de campaña y canal de cada día. Se avisa de cualquier cambio de composición sin descartar registros. Este control mide presencia, no ponderaciones de gasto. [Implementación de ambos modos](../src/campaignlens/comparison.py)

## Informes ejecutivos

`workspace.py` y `comparison_view.py` entregan a la interfaz un objeto `Report` con los mismos KPI que se acaban de presentar. La tabla y el archivo comparten la función de cálculo de diferencias, con valores sin redondear. Cuando las posiciones diarias difieren se omiten tanto las diferencias como la interpretación comparativa. Una selección sin resultados no genera informe. Los avisos de medición y el número de filas repetidas se refieren al archivo completo. Los filtros de Calidad solo cambian la vista de diagnóstico.

[El generador HTML](../src/campaignlens/report.py) escapa las etiquetas y utiliza un catálogo fijo de orígenes, tipos de archivo y fórmulas. El documento incorpora la [hoja de estilo de pantalla e impresión](../.streamlit/report.css). Contiene datos agregados y los nombres seleccionados, sin incluir el nombre del CSV, las filas, los textos de consultas ni recursos remotos. El botón de Streamlit identifica el contenido por una parte de su SHA-256 y descarga los bytes de la selección actual sin reenviar consultas. El informe se genera en memoria y la persona que lo descarga decide dónde guardarlo.

## Calidad del archivo

`quality.py` numera los registros del conjunto validado antes de aplicar los filtros. Dentro del periodo, compara las fechas del CSV completo con las del grupo elegido. Para cada día distingue entre registros del grupo, registros exclusivos de otros grupos y ausencia total de observaciones. `quality_view.py` presenta un año de calendario cada vez, con un máximo de 366 fechas en el detalle. El resumen sigue cubriendo todo el intervalo.

El diagnóstico agrupa por los nueve campos canónicos y enlaza cada repetición con el primer registro del grupo de coincidencias. Las columnas descartadas en la carga podrían distinguir filas que aquí coinciden. Los avisos de medición reutilizan `measurement_flags` del cargador y los indicadores indefinidos proceden de `calculate_kpis`. El informe conserva una entrada por registro señalado, incluso si cumple varias condiciones. La tabla envía al navegador hasta 200 de esas entradas por página. El procesamiento se hace en Pandas sin modificar el conjunto activo ni consultar al proveedor.

La sesión cambia las claves de los controles de Comparar y Calidad al sustituir la fuente o su contenido. `dataset_source` identifica el origen activo. Retirar un archivo activo devuelve la sesión a la portada y retira su informe. Un archivo sin seleccionar se puede retirar sin interrumpir la demo. Así el navegador descarta las selecciones anteriores junto con el estado del servidor. Cada vista conserva sus filtros al navegar dentro de un mismo archivo.

## De la pregunta al resultado

Sin clave del proveedor, `guided.py` acepta solo preguntas de un catálogo fijo y recupera su sentencia de `demo_queries.py`. Al pulsar **Ver resultado**, `execute_query` valida y ejecuta la sentencia por el mismo camino que las propuestas de IA. La aplicación muestra el texto inicial en **SQL predefinido**. La selección de un ejemplo en una instancia con clave prepara una pregunta editable para el flujo de IA.

| Etapa | Implementación |
|---|---|
| Propuesta SQL | `llm_client.py` envía la pregunta en español y las instrucciones estáticas a la API Responses. Solicita `Structured Outputs` con un esquema JSON y valida el resultado con Pydantic. La respuesta identifica `sql` u `out_of_scope`. |
| Validación de estructura | `sql_validator.py` analiza el AST en dialecto DuckDB. Solo admite un `SELECT` sobre `campaigns`, con columnas y operaciones permitidas. Regenera el SQL validado y aplica el tope de 1.000 filas de salida. |
| Ejecución | `db.py` abre una conexión nueva en memoria, registra las columnas canónicas como `campaigns` y comprueba que DuckDB reconozca una única sentencia `SELECT`. El motor devuelve las columnas y filas calculadas. |
| Presentación | `analysis.py` coordina el flujo. `presentation.py`, `explanations.py` y `workspace.py` muestran los resultados en español con interpretaciones deterministas cuando el SQL y las filas permiten establecerlas. La tabla conserva acceso a los valores originales. El gráfico aparece si la forma de los resultados es compatible. El desplegable «SQL generado» enseña la propuesta, que el validador regenera antes de ejecutarla. |

Los cálculos usan los valores sin formatear. Para mostrar importes, tasas y ROAS, `presentation.py` redondea la representación decimal a dos posiciones con `ROUND_HALF_UP`. `report.py` resta las representaciones decimales antes del redondeo y suprime el signo de las diferencias redondeadas a cero. La suma previa en coma flotante conserva sus limitaciones. En las tablas de origen y de diagnóstico, si un recuento alcanza 2⁵³ se presenta esa columna como texto para evitar que el navegador altere sus unidades.

Los encabezados de la tabla y los ejes identifican la operación cuando la expresión SQL la determina. Por ejemplo, `AVG(spend)` se muestra como «Inversión media (€)». Un alias por sí solo no establece una unidad. Las barras de una consulta respetan el orden devuelto por DuckDB si hay `ORDER BY`. Sin orden explícito se prioriza el valor descendente, con desempate por categoría y nulos al final. Las líneas temporales siguen el orden cronológico para conectar fechas consecutivas. Si el gráfico reordena las filas, el eje indica el criterio.

Para una única columna mensual reconocida se comprueban ambos extremos del CSV contra los meses devueltos. La nota de cobertura también aparece cuando solo hay una fila. Los filtros del SQL pueden reducir más la muestra. Los meses sin observaciones quedan sin imputar. [Diseño y validación de la interfaz](F4_5_DESIGN.md#cierre-de-f45)

La sesión conserva el último resultado, asociado a la pregunta enviada y al identificador de la fuente, que incluye el tipo de origen y el SHA-256 de los bytes del CSV. Cambiar de dataset limpia el resultado, el ejemplo de IA y el borrador de la pregunta libre. Editar la pregunta oculta un resultado que corresponda a otra. La selección de otra consulta preparada descarta el resultado anterior. Cada modo requiere pulsar su botón de ejecución para obtener un resultado nuevo. [Interfaz y gestión de sesión](../app.py)

## Datos, errores y límites de aislamiento

- **Datos.** OpenAI recibe la pregunta enviada, el esquema estático y las instrucciones con definiciones de métricas y ejemplos SQL. El archivo, sus filas y los resultados de DuckDB se procesan en Streamlit y se excluyen de la petición a OpenAI. La petición usa `store=false`. En Community Cloud el servidor es remoto. Las tablas y gráficos se entregan al navegador de la sesión. Usa CSV sintéticos y evita datos sensibles en preguntas. [Despliegue y secretos del servidor](F5_DEPLOYMENT.md)
- **Errores.** Un CSV inválido se rechaza al cargarlo. Sin clave, la interfaz deshabilita la IA. La app diferencia preguntas fuera de alcance, rechazos del proveedor, errores de generación, validación o ejecución y resultados vacíos. Los errores de consulta se presentan con mensajes controlados. El dashboard depende del CSV validado y funciona sin OpenAI.
- **Recursos y aislamiento.** La configuración de DuckDB desactiva el acceso externo, los escaneos de sustitución de Python, la instalación y carga automática de extensiones y el volcado temporal a disco. El motor usa un hilo, un ajuste de 256 MB para la memoria que administra y un plazo nativo de cinco segundos de ejecución. La carga del CSV, las llamadas al proveedor y la validación quedan fuera de ese plazo. El tope de salida puede requerir recorrer el dataset completo. Estas barreras actúan en el mismo proceso de Streamlit. Para cargas sensibles o multiusuario que requieran aislamiento fuerte habría que separar procesos y aplicar límites externos. [Configuración del ejecutor](../src/campaignlens/db.py) · [Auditoría de calidad y seguridad](F4_1_QUALITY_SECURITY.md)
