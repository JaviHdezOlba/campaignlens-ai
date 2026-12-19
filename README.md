# CampaignLens AI

**[Abrir la demo pública](https://campaignlens-ai.streamlit.app/)** · [Ver el vídeo (18:59)](https://drive.google.com/file/d/197i4ivOfdOtbXUgirVd7auzMwD-aPmOt/view?usp=drive_link) · [Ver la presentación](https://docs.google.com/presentation/d/1Iyg63ufXyezJ-5AZeHfW7c8nBh9pFQ9j/edit?slide=id.p1#slide=id.p1) · [Instalar en local](#instalación-y-ejecución-local) · [Arquitectura](docs/ARCHITECTURE.md) · [Pruebas](#evaluación-reproducible)

**¿Ha subido el coste por conversión o faltan días en el archivo?** Antes de ajustar el presupuesto, una agencia necesita saber si puede comparar dos semanas de actividad. CampaignLens AI convierte un CSV de campañas en un panel con 14 indicadores y un informe que conserva las cifras, las fórmulas y los avisos de cobertura.

La demo pública funciona **sin cuenta ni clave de API**. Puedes comparar campañas, detectar filas repetidas y ejecutar cinco consultas preparadas. La [consulta libre en español](#consultas-en-lenguaje-natural) requiere una instancia con IA habilitada. Si Streamlit está en reposo, pulsa **Yes, get this app back up!** y espera a que cargue.

## La aplicación en uso

![Resumen de la demo con inversión, ingresos, ROAS, CTR y dos gráficos de inversión](docs/assets/campaign-overview.jpg)

*Ejecución local con 840 registros sintéticos y 105 fechas con datos. Los indicadores cubren el periodo completo. Cada minigráfico muestra las últimas 14 fechas observadas con su propia escala.*

### Prueba la demo pública sin clave de API

Abre la [demo](https://campaignlens-ai.streamlit.app/) y pulsa **Explorar la demostración** en la [pantalla inicial](docs/assets/campaign-start.jpg). Puedes seguir este caso con los datos sintéticos incluidos.

1. **Revisa el archivo.** En **Resumen** verás 840 registros repartidos en 105 fechas. Para probar los avisos, entra en **Calidad → Gestionar datos → Probar ejemplo con avisos**. Filtra por **Canal → Social**. Los registros 3 y 4 coinciden en los nueve campos. [Ver las filas señaladas](docs/assets/quality-review.jpg)
2. **Recupera la demo inicial** con **Gestionar datos → Usar datos de demostración**. En **Consultas**, elige **Mayor inversión por campaña** y pulsa **Ver resultado**. La campaña **Brand - Search** acumula **59.450,79 €** en todo el archivo. Abre **SQL predefinido** para comprobar el cálculo. [Ver el resultado y el SQL](docs/assets/guided-query.jpg)
3. **Compara dos periodos.** En **Comparar → Periodos**, selecciona **Todo el CSV** y **30 días**. Las dos ventanas tienen registros en las mismas diez posiciones. La más reciente suma 492 conversiones frente a 398 en la anterior, una diferencia de **94 conversiones**.
4. **Cambia a 7 días** y pulsa **Descargar informe**. El coste observado pasa de **35,83 €** a **40,18 €** por conversión. La primera semana solo tiene datos del miércoles y el sábado. La segunda, del martes, el viernes y el lunes. El informe conserva ambos costes y deja un guion en la diferencia.

**¿Qué le dirías al cliente?** El coste observado es mayor, pero los días registrados son distintos. Antes de reducir el presupuesto, conviene comprobar si faltan filas en la exportación y repetir el análisis con las dos semanas completas.

También puedes comparar **Search** y **Social** en **Comparar → Canales**. Ambos canales comparten 105 fechas en todo el archivo y tres en los últimos siete días.

![Comparación de Search y Social sobre 105 fechas comunes con la diferencia de cada métrica](docs/assets/campaign-comparison.jpg)

## Funcionalidades

La [especificación del producto](docs/SPEC.md) detalla las reglas de cálculo, los límites del CSV y los criterios de aceptación de cada vista.

- **Explorar y validar datos.** Usa la demo sintética reproducible o carga un CSV de hasta 10 MiB. La vista identifica el origen, el periodo y el número de registros, campañas y canales.
- **Leer el rendimiento.** Consulta 14 KPI, la inversión diaria o mensual y el reparto por canal. Si hay más de diez canales, el gráfico destaca los diez con mayor inversión y **Ver todos los canales** conserva el desglose completo. La vista mensual marca los meses cortados por las fechas del CSV.
- **Comparar dos grupos.** Elige campañas o canales y acota el periodo a los últimos 7, 30 o 90 días naturales o al rango completo del archivo. Cada grupo conserva todas sus filas en las fechas compartidas. Las diferencias se calculan como B − A antes del redondeo. Las tasas se expresan en puntos porcentuales.
- **Comparar periodos.** Observa cómo cambian los 14 KPI entre dos intervalos consecutivos de igual duración para todo el CSV, una campaña o un canal.
- **Descargar un informe.** Guarda las cifras del resumen o la comparación activa junto con su contexto, las fórmulas y una lectura breve de los resultados cuando hay datos comparables.
- **Revisar el CSV.** Detecta días sin registros, filas que coinciden en los nueve campos y avisos de medición. Comprueba qué ratios quedan sin definir para cada selección.
- **Consultar sin clave.** Consulta el coste por lead de cada campaña, la campaña con mayor inversión, el canal con mayor CTR o ROAS y la inversión mensual. Las cinco consultas usan SQL fijo y se ejecutan en el servidor de la app sin contactar con OpenAI. En caso de empate, las preguntas por el valor más alto eligen un solo grupo por orden de nombre. El ranking de ROAS omite los canales sin inversión positiva o sin un ratio finito.
- **Preguntar en español con IA.** Elige un ejemplo o redacta tu pregunta. La app muestra una tabla y el SQL en un desplegable, además de un gráfico y una explicación determinista cuando el resultado lo permite. Puedes consultar los valores originales de DuckDB.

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

Activa el entorno con `.\.venv\Scripts\Activate.ps1` en Windows PowerShell o con `source .venv/bin/activate` en macOS/Linux. En Windows, `py -3.12 -m venv .venv` selecciona la versión explícitamente.

```bash
python -m pip install -r requirements.txt
python -m pip check
python -m streamlit run app.py
```

Abre la dirección que muestra Streamlit y pulsa **Explorar la demostración** o **Gestionar datos**. Sin `OPENAI_API_KEY` están disponibles el resumen, el comparador, la revisión de calidad y las consultas preparadas.

<details>
<summary>Windows · Si PowerShell bloquea la activación del entorno</summary>

Después de crear `.venv`, usa directamente su intérprete desde la raíz del proyecto. Así puedes mantener la política de ejecución del equipo.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m streamlit run app.py
```

</details>

`requirements.txt` instala el paquete editable y las dependencias de producción declaradas en [`pyproject.toml`](pyproject.toml). Usa un entorno nuevo para evitar mezclar instalaciones de NumPy y PyArrow. Con Python 3.12 se han probado conjuntamente NumPy 2.0.0, Pandas 2.2.2 y Plotly 5.23.0. Para desarrollo, instala `python -m pip install -e ".[dev]"`. [Variables de configuración](.env.example) · [Guía de despliegue y secretos](docs/F5_DEPLOYMENT.md)

## Contrato CSV y KPI

Usa UTF-8, cabecera, separador coma y punto decimal. Cada fila representa una observación por fecha, campaña y canal. Las nueve columnas son obligatorias. Las adicionales se descartan. [CSV sintético de ejemplo](data/demo_campaigns.csv)

| Campos | Tipo y significado |
|---|---|
| `date` | Fecha ISO `YYYY-MM-DD` |
| `campaign`, `channel` | Texto no vacío |
| `impressions`, `clicks`, `leads`, `conversions` | Enteros no negativos en rango `int64` |
| `spend`, `revenue` | Importes finitos no negativos en euros |

Los datos obligatorios inválidos impiden la carga. Si se registran más clics que impresiones o más conversiones que leads, la interfaz señala la inconsistencia. Los importes se almacenan en `float64`. Se rechazan los caracteres nulos y los importes fuera del rango representable, incluidos los que se convertirían en cero. Las cifras monetarias, las tasas y el ROAS se presentan con dos decimales. Si hay un empate exacto en el redondeo decimal, se redondea alejándose de cero.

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

## Cómo interpretar las comparaciones

### Campañas o canales

El periodo termina en la fecha máxima del CSV, aunque ese día solo tenga registros de un tercer grupo. El comparador muestra los días naturales del intervalo, los días con datos de ambos grupos y los exclusivos de cada uno. Si los grupos carecen de fechas comunes, la app indica cómo ampliar la selección. Los filtros se aplican solo a esta vista.

En la demo completa, Search obtiene un ROAS de **4,01x** y Social de **2,20x** en las mismas 105 fechas. La diferencia es **−1,81x**. La tabla describe la muestra observada. Para comparar eficacia también habría que considerar objetivos, audiencia y atribución.

### Periodos consecutivos

En **Comparar → Periodos** elige 7, 30 o 90 días naturales. El intervalo B termina en la última fecha del CSV. El intervalo A abarca los 7, 30 o 90 días inmediatamente anteriores, según la duración elegida. Ambas ventanas mantienen sus límites al filtrar por grupo.

Aunque coincidan los días observados, las campañas activas pueden cambiar. Para cada posición con datos se contrastan las parejas de campaña y canal presentes en A y B. Si difieren, un aviso en pantalla y en el informe indica a cuántos días afecta. Interpretar ese cambio requiere conocer también los objetivos y la atribución de cada campaña.

En la demo, del 11 de septiembre al 10 de octubre de 2026 hay 398 conversiones y del 11 de octubre al 9 de noviembre hay 492. Los dos tramos tienen datos los días 3, 6, 9 y así sucesivamente hasta el día 30 de cada intervalo. Sobre esas observaciones, la inversión pasa de 16.475,01 € a 20.155,96 € y el coste por conversión de 41,39 € a 40,97 €.

![Comparación de dos periodos de 30 días con diez fechas observadas en cada uno](docs/assets/campaign-periods.jpg)

Con **7 días**, A tiene registros en dos días y B en tres. La tabla conserva los valores de cada lado y muestra un guion en la diferencia. Se aplica la misma regla si hay igual número de días con registros pero ocupan posiciones distintas dentro del intervalo. Si falta historial para cubrir ambos intervalos o uno carece de observaciones, la aplicación explica el motivo y omite la tabla y la descarga.

## Cómo guardar un informe ejecutivo

En **Resumen** o en una comparación con resultados pulsa **Descargar informe**. El [informe de ejemplo](docs/assets/executive-report.jpg) incluye el origen, las fechas, la cobertura, los 14 KPI, las unidades y los cálculos. Las diferencias usan las cifras antes de redondear. Por eso el coste por conversión del ejemplo baja 0,43 € aunque al restar las dos cifras visibles se obtengan 0,42 €.

El archivo HTML se abre sin conexión. Para conservarlo como PDF, usa **Imprimir → Guardar como PDF** en el navegador. Revisa los nombres de los grupos seleccionados y las cifras antes de compartirlo. El informe excluye las filas originales, el nombre del archivo cargado, las preguntas y el SQL.

## Cómo revisar la calidad del CSV

En **Calidad** elige todo el archivo, un canal o una campaña. El [calendario de la demo](docs/assets/campaign-quality.jpg) muestra 105 días con datos de los 313 que abarca el CSV. La frecuencia de exportación puede explicar los huecos. Una fila con todos los importes y recuentos a cero sí cuenta como observación.

El [ejemplo con avisos](docs/examples/quality-review.csv) permite seguir dos comprobaciones. Los registros 3 y 4 tienen 24 clics para 20 impresiones y 4 conversiones para 3 leads. El registro 4 también coincide con el 3 en las nueve columnas validadas. Revisa la atribución y las columnas adicionales del archivo original antes de decidir si hay que corregirlo. La app conserva todas las filas. El resumen y los informes incluyen el número de repeticiones del archivo completo cuando las hay.

El primer registro después de la cabecera es el 1. Los filtros conservan esa numeración. Si hay más de 200 filas señaladas, la búsqueda y la descarga de la tabla se limitan a la página visible. Para volver a la demo abre **Gestionar datos** y pulsa **Usar datos de demostración**.

## Consultas en lenguaje natural

1. Selecciona la demo o carga un CSV y entra en **Consultas con IA** en una instancia habilitada.
2. Escribe una pregunta de hasta 500 caracteres y pulsa **Ejecutar consulta**. Elegir un ejemplo solo rellena el campo.
3. Revisa la explicación, la tabla, el gráfico si procede y **SQL generado**. El resultado se vincula a la pregunta enviada y al CSV activo. Cambiar de fuente o contenido borra la respuesta y el borrador de la pregunta. Al retirar el CSV activo se vuelve a la portada. Si se retira un archivo mientras se usa la demo, la demo sigue activa.

### Un ejemplo de consulta libre

«¿Cuánto se invirtió en Social durante febrero de 2026?» En el [caso A13 de la evaluación del 11 de diciembre de 2026](docs/F4_RESULTS.md#desglose-de-los-20-casos), el modelo propuso esta consulta sobre el CSV sintético.

```sql
SELECT SUM(spend) AS total_spend
FROM campaigns
WHERE channel = 'Social'
  AND date >= DATE '2026-02-01'
  AND date < DATE '2026-03-01'
```

La interfaz muestra la propuesta del modelo. El [validador](src/campaignlens/sql_validator.py) usa SQLGlot para comprobar su estructura y regenerar la consulta con un límite de 1.000 filas de salida. [DuckDB](src/campaignlens/db.py) ejecuta esa versión en memoria. En este caso suma todas las filas que cumplen el filtro y devuelve un único valor, **4.032,45 €**.

Puedes revisar la [respuesta archivada](docs/evidence/f4_live_2026-12-11.json) sin acceso a la instancia privada. Las [cinco consultas de la demo pública](src/campaignlens/demo_queries.py) usan SQL predefinido.

## Seguridad y privacidad

- Solo se acepta un `SELECT` sobre `campaigns`, con columnas, funciones y operaciones permitidas. Se bloquean escrituras, acceso externo, `JOIN`, subconsultas y CTE. El SQL está limitado a 8.192 caracteres y la salida, a 1.000 filas.
- Cada consulta se ejecuta en una conexión nueva de DuckDB en memoria. La ejecución tiene un plazo nativo de cinco segundos, con el acceso externo, las extensiones automáticas y el volcado a disco desactivados.
- Streamlit procesa los CSV y calcula los resultados en el servidor, remoto en Community Cloud. OpenAI recibe la pregunta, el esquema y las instrucciones estáticas. Las filas del CSV y los resultados de DuckDB se excluyen de la solicitud, que usa `store=false`. Usa datos sintéticos y evita incluir información sensible en las preguntas.
- La clave se configura en el servidor de la demo privada, con acceso por invitación y controles de gasto. Consulta el [anexo de arquitectura](docs/ARCHITECTURE.md#datos-errores-y-límites-de-aislamiento) y la [auditoría de seguridad](docs/F4_1_QUALITY_SECURITY.md).

## Evaluación reproducible

El benchmark F4 fijó **20 preguntas** sobre los 840 registros sintéticos. Evalúa **16 consultas analíticas** frente a un oráculo independiente de Pandas y **4 preguntas fuera de alcance**. El evaluador del benchmark comprueba resultados, dimensiones, unidades y orden cuando se requiere.

| Ejecución real del 11/12/2026 · `gpt-6.2-sol` | Resultado |
|---|---:|
| Éxito global | **20/20** |
| Consultas analíticas correctas · SQL válido · ejecuciones satisfactorias | 16/16 en cada medida |
| Analíticas incluidas en el prompt · resto de analíticas | 3/3 · 13/13 |
| Rechazo correcto fuera de alcance | 4/4 |
| Latencia media · P95 | 1,563 s · 1,955 s |
| Tokens de entrada · salida | 15.811 · 1.057 |
| Coste total estimado en esa ejecución | 0,042192 USD |

Los resultados corresponden a estas 20 preguntas y a un único CSV sintético. Tres preguntas analíticas ya figuraban en las instrucciones del modelo. La precisión ante preguntas y archivos nuevos sigue sin medirse. La ejecución auditada corresponde al commit [`367f1f8`](https://github.com/JaviHdezOlba/campaignlens-ai/commit/367f1f8b2393e8a0ccf512cd9d7d0966525df824). El informe contiene los SHA-256 del CSV normalizado a LF, el prompt y la evidencia. [Metodología](docs/F4_EVALUATION.md) · [Resultados, hashes y desglose de coste](docs/F4_RESULTS.md#identificación-de-la-ejecución) · [Evidencia JSON](docs/evidence/f4_live_2026-12-11.json)

La [integración continua](https://github.com/JaviHdezOlba/campaignlens-ai/actions/workflows/ci.yml) ejecuta Ruff y Pytest con Python 3.12 y 3.13. El registro de Pytest muestra las pruebas superadas y la cobertura de sentencias y ramas de cada revisión. F4 mide por separado el acierto del modelo en las preguntas del protocolo.

Para repetir las comprobaciones sin llamar a OpenAI, instala el extra `dev` y ejecuta estos comandos desde la raíz del clon Git.

```bash
python -m ruff check .
python -m pytest -q -W error --cov=campaignlens --cov=app --cov-branch --cov-report=term-missing
python -m campaignlens.benchmark
```

Si en Windows Pytest muestra `PermissionError` al crear archivos en `pytest-of-…`, usa la [alternativa de PowerShell con una carpeta temporal nueva](docs/F4_1_QUALITY_SECURITY.md#reproducción-local). Reserva esa carpeta solo para las pruebas, ya que Pytest puede vaciar la ruta indicada en `--basetemp`.

Las [pruebas de casos límite](tests/test_workspace_edges.py) reproducen cambios de archivo, meses incompletos, importes extremos y cambios de composición. El comando `python -m campaignlens.benchmark` usa un proveedor simulado y guarda el informe en `benchmark-results/offline/`. El evaluador requiere Git y un clon con un commit identificable para registrar la procedencia del código. Una descarga ZIP carece de esos metadatos. [Instalación desde un clon](#instalación-y-ejecución-local) · [Validación histórica de F5A](docs/F5_DEPLOYMENT.md#7-validación-de-f5a)

## Despliegue público y privado

Las dos instancias usan Streamlit Community Cloud, Python 3.12 y `app.py`. Se actualizan por separado y pueden ejecutar versiones distintas del [repositorio](https://github.com/JaviHdezOlba/campaignlens-ai).

| Instancia | Rama | Acceso |
|---|---|---|
| [Demo pública](https://campaignlens-ai.streamlit.app/) | `main` | Acceso directo. Incluye las cinco consultas preparadas y tiene desactivada la consulta libre. |
| [Instancia privada con IA](https://campaignlens-ai-evaluacion.streamlit.app/) | `deploy/evaluacion` | Streamlit gestiona las invitaciones. La clave de OpenAI se configura en el servidor. |

La aplicación no requiere cuentas propias. El [manual de despliegue](docs/F5_DEPLOYMENT.md) explica cómo verificar los accesos, configurar los secretos y comprobar la disponibilidad.

## Limitaciones

- El análisis es descriptivo y requiere un CSV canónico. La demo y el benchmark usan datos sintéticos. Las predicciones, inferencias causales y datos externos quedan fuera del alcance.
- La generación puede producir SQL inválido o preguntas fuera de alcance. La interfaz muestra gráficos solo para formas de resultado compatibles. La tabla permite comprobar los valores originales.
- DuckDB y el resto de la aplicación comparten proceso. El ajuste de memoria de DuckDB y el límite de filas restringen partes del trabajo. El producto está diseñado para demostración y evaluación con datos sintéticos. [Riesgos residuales](docs/F4_1_QUALITY_SECURITY.md#riesgos-residuales-y-alcance)

## Estructura del repositorio

```text
app.py                    Interfaz Streamlit y coordinación de la sesión
.streamlit/               Configuración de Streamlit y estilos
src/campaignlens/         Carga, KPI, comparaciones, informes, calidad, consultas y validación SQL
data/                     CSV sintético y casos congelados del benchmark
tests/                    Pruebas automatizadas
docs/                     Arquitectura, calidad, diseño, despliegue y evidencia F4
requirements.txt          Instalación de producción
pyproject.toml            Paquete, dependencias y configuración de herramientas
scripts_generate_demo.py  Generador de la demo
```
