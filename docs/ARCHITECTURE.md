# Arquitectura de CampaignLens AI

La aplicación es un monolito Python. Streamlit gestiona la interfaz y la sesión. Pandas y DuckDB procesan los datos en el servidor de Streamlit. OpenAI interviene únicamente en la propuesta de SQL tras un envío explícito, cuando el despliegue tiene habilitadas las consultas con IA.

```mermaid
flowchart TD
    Browser["Navegador"]
    Provider["OpenAI Responses API"]
    subgraph Server["Servidor Streamlit"]
        UI["Interfaz y sesión"]
        Load["Demo sintética o CSV cargado<br/>Carga y validación"]
        Frame["DataFrame de Pandas validado"]
        KPIs["Resumen<br/>14 KPI y gráficos de inversión"]
        Client["Cliente Responses<br/>Structured Outputs y Pydantic"]
        Guard["SQLGlot<br/>Valida y regenera el SELECT"]
        Engine["DuckDB en memoria<br/>Ejecuta sobre campaigns"]
        Report["Formato y explicación deterministas<br/>Tabla, gráfico opcional y SQL visible"]
        UI --> Load --> Frame --> KPIs
        UI -->|Pregunta enviada| Client
        Client -->|SQL propuesto| Guard --> Engine
        Frame -->|Columnas canónicas| Engine
        Engine -->|Filas y columnas| Report
    end
    Browser <-->|CSV y acciones / vistas y resultados| UI
    Client -->|Pregunta, esquema e instrucciones| Provider
    Provider -->|Propuesta estructurada| Client
```

## Del CSV al dashboard

1. `app.py` selecciona la demo incluida o el CSV cargado. `data_loader.py` valida el límite de 10 MiB, el formato UTF-8, la cabecera y los tipos y rangos de las nueve columnas canónicas. Las columnas adicionales se descartan. Las inconsistencias `clicks > impressions` y `conversions > leads` se señalan en la interfaz.
2. `metrics.py` calcula seis totales y ocho ratios de sumas sobre el DataFrame validado. Los ratios con denominador cero o resultado no finito se muestran como `N/D`. `charts.py` construye la evolución de inversión diaria o mensual y el reparto por canal a partir de los datos. La vista mensual indica los meses cortados por el rango del CSV y conserva los importes observados. [Contrato y definiciones de los KPI](../README.md#contrato-csv-y-kpi)

## De la pregunta al resultado

| Etapa | Implementación |
|---|---|
| Propuesta SQL | `llm_client.py` envía la pregunta en español y las instrucciones estáticas a la API Responses. Solicita `Structured Outputs` con un esquema JSON y valida el resultado con Pydantic. La respuesta identifica `sql` u `out_of_scope`. |
| Validación de estructura | `sql_validator.py` analiza el AST en dialecto DuckDB. Solo admite un `SELECT` sobre `campaigns`, con columnas y operaciones permitidas. Regenera el SQL validado y aplica el tope de 1.000 filas de salida. |
| Ejecución | `db.py` abre una conexión nueva en memoria, registra las columnas canónicas como `campaigns` y comprueba que DuckDB reconozca una única sentencia `SELECT`. El motor devuelve las columnas y filas calculadas. |
| Presentación | `analysis.py` coordina el flujo. `presentation.py`, `explanations.py` y `workspace.py` muestran los resultados en español con interpretaciones deterministas cuando el SQL y las filas permiten establecerlas. La tabla conserva acceso a los valores originales. El gráfico aparece si la forma de los resultados es compatible. El desplegable «SQL generado» enseña la propuesta, que el validador regenera antes de ejecutarla. |

Los encabezados de la tabla y los ejes identifican la operación cuando la expresión SQL la determina. Por ejemplo, `AVG(spend)` se muestra como «Inversión media (€)». Un alias por sí solo no establece una unidad. Las barras de una consulta respetan el orden devuelto por DuckDB si hay `ORDER BY`. Sin orden explícito se prioriza el valor descendente, con desempate por categoría y nulos al final. Las líneas temporales siguen el orden cronológico para conectar fechas consecutivas. Si el gráfico reordena las filas, el eje indica el criterio.

El gráfico de una consulta mensual muestra una nota cuando el último mes devuelto coincide con el mes de la última fecha del CSV y el archivo termina antes del cierre de ese mes. La nota describe la cobertura del CSV sin imputar registros ni cambiar los resultados. [Diseño y validación de la interfaz](F4_5_DESIGN.md#cierre-de-f45)

La sesión conserva el último resultado, asociado a la pregunta enviada y al identificador de la fuente, que incluye el tipo de origen y el SHA-256 de los bytes del CSV. Cambiar de dataset limpia el resultado. Editar la pregunta oculta un resultado que corresponda a otra. Solo el botón de ejecución activa una consulta nueva. [Interfaz y gestión de sesión](../app.py)

## Datos, errores y límites de aislamiento

- **Datos.** OpenAI recibe la pregunta enviada, el esquema estático y las instrucciones con definiciones de métricas y ejemplos SQL. El archivo, sus filas y los resultados de DuckDB se procesan en Streamlit y se excluyen de la petición a OpenAI. La petición usa `store=false`. En Community Cloud el servidor es remoto. Las tablas y gráficos se entregan al navegador de la sesión. Usa CSV sintéticos y evita datos sensibles en preguntas. [Despliegue y secretos del servidor](F5_DEPLOYMENT.md)
- **Errores.** Un CSV inválido se rechaza al cargarlo. Sin clave, la interfaz deshabilita la IA. La app diferencia preguntas fuera de alcance, rechazos del proveedor, errores de generación, validación o ejecución y resultados vacíos. Los errores de consulta se presentan con mensajes controlados. El dashboard depende del CSV validado y funciona sin OpenAI.
- **Recursos y aislamiento.** La configuración de DuckDB desactiva el acceso externo, los escaneos de sustitución de Python, la instalación y carga automática de extensiones y el volcado temporal a disco. El motor usa un hilo, un ajuste de 256 MB para la memoria que administra y un plazo nativo de cinco segundos de ejecución. La carga del CSV, las llamadas al proveedor y la validación quedan fuera de ese plazo. El tope de salida puede requerir recorrer el dataset completo. Estas barreras actúan en el mismo proceso de Streamlit. Para cargas sensibles o multiusuario que requieran aislamiento fuerte habría que separar procesos y aplicar límites externos. [Configuración del ejecutor](../src/campaignlens/db.py) · [Auditoría de calidad y seguridad](F4_1_QUALITY_SECURITY.md)
