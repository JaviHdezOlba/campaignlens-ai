# CampaignLens AI — Especificación funcional y técnica (v1.0)

**Proyecto:** Trabajo de Fin de Máster — Máster en Desarrollo con IA E.3, BIG school  
**Estado:** especificación de partida; no constituye todavía un proyecto implementado.  
**Fecha:** 8 de octubre de 2026  
**Objetivo de gestión:** MVP defendible, reproducible y de alcance reducido.

## 0. Base documental y decisiones de diseño

Esta especificación se ha preparado tomando como referencia el documento aportado por el alumno, **«Documentación complementaria TFM»** (2 páginas). Según dicho documento:

- Se solicita una **aplicación real y original**, adecuada al nivel del alumno y a sus intereses; se admite cualquier tipología de software y tecnología.
- Los entregables exigidos incluyen **README detallado**, **código fuente en GitHub**, **presentación en slides** y **vídeo explicativo con captura de pantalla obligatoria**. La aparición del alumno en cámara es opcional.
- La **publicación/despliegue está recomendada siempre que sea posible**, no formulada en el documento como requisito absoluto.
- El repositorio debe ser **público**, salvo justificación expresa del carácter privado, en cuyo caso hay que conceder acceso a la dirección especificada en las instrucciones.
- El documento señala **20/07/2026** como fecha de entrega, anterior a la fecha de esta especificación. **Debe confirmarse el plazo real de la edición**; no se asumirá que esta fecha sigue vigente.

**Distinción importante:** pruebas automatizadas, análisis de seguridad, CI/CD, benchmark y Docker **no se enumeran como exigencias explícitas** en este PDF. Se incorporarán solo cuando aporten una mejora clara al producto o su defensa, sin incrementar excesivamente el esfuerzo.

## 1. Objetivo

Construir **CampaignLens AI**, una aplicación web que permita cargar un archivo CSV de rendimiento de campañas digitales, visualizar indicadores consolidados y hacer preguntas en lenguaje natural que el sistema traduzca a **consultas SQL restringidas** sobre esos datos. Las respuestas combinarán resultados verificables, tabla, visualización cuando proceda y una interpretación limitada a la evidencia disponible.

**Resultado esperado:** una demo funcional y públicamente accesible si el despliegue resulta viable, acompañada de código, instrucciones, presentación y vídeo de demostración.

**Criterio de éxito del producto:** un usuario sin conocimientos de SQL puede contestar preguntas analíticas predefinidas sobre un CSV sintético sin editar código.

## 2. Problema y usuario destinatario

Los datos de campañas suelen estar repartidos por filas de fecha, campaña y canal. Responder consultas sencillas —campaña con peor CPL, evolución temporal, presupuesto ejecutado o ROAS por canal— requiere agrupar datos, aplicar definiciones de métricas correctas y visualizar resultados.

**Usuario primario:** analista de marketing o responsable de campañas que maneja CSV y necesita respuestas descriptivas rápidas.

**Propuesta de valor:** automatizar el paso de pregunta → consulta cuantitativa → resultado explicable, minimizando respuestas numéricas no sustentadas por los datos.

**Límite de producto:** no diagnostica causalidad, no evalúa incrementabilidad, no predice resultados y no recomienda redistribuciones presupuestarias de forma automática.

## 3. Historias de usuario y criterios de aceptación

| ID | Historia de usuario | Criterio verificable | Prioridad |
|---|---|---|---|
| HU-01 | Como usuario, quiero explorar la demo sin aportar datos propios. | Existe un CSV sintético incluido y un botón para cargarlo. | P0 |
| HU-02 | Quiero cargar un CSV de campañas. | Un CSV válido se carga; un CSV inválido muestra errores concretos. | P0 |
| HU-03 | Quiero conocer rápidamente mis indicadores. | Hay KPIs calculados con cocientes de sumas y gráficos simples. | P0 |
| HU-04 | Quiero preguntar en español por mis campañas. | Se genera y ejecuta una consulta SQL validada y se muestra su resultado. | P0 |
| HU-05 | Quiero comprobar el cálculo usado. | La respuesta permite ver la consulta SQL y la tabla de resultados. | P0 |
| HU-06 | Quiero una explicación comprensible. | La explicación distingue hechos calculados de datos no disponibles. | P0 |
| HU-07 | Quiero que la aplicación no ejecute SQL de modificación o acceso externo. | Las pruebas bloquean instrucciones y funciones no permitidas. | P0 |
| HU-08 | Quiero ver tendencias o comparaciones. | Un resultado compatible puede mostrarse mediante gráfico. | P1 |
| HU-09 | Quiero una experiencia robusta si falla el modelo. | Hay mensaje de error, no se inventa respuesta y el dashboard sigue operativo. | P0 |
| HU-10 | Quiero saber que el producto funciona. | Hay batería de pruebas y evaluación reproducible documentadas. | P1 |

**P0** = necesario para el MVP. **P1** = deseable solo si P0 está cerrado.

## 4. Alcance funcional del MVP

1. **Inicio / demo:** descripción breve, botón «Usar dataset de ejemplo» y cargador de CSV.
2. **Validación:** comprobación de columnas, tipos, fechas, nulos y magnitudes no negativas; informes comprensibles de errores o advertencias.
3. **Dashboard:** totales y ratios; al menos un gráfico de evolución temporal y uno de comparación entre canales/campañas.
4. **Consulta en lenguaje natural:** campo de texto y ejemplos pulsables, en español.
5. **Generación SQL:** el LLM devuelve una consulta de lectura compatible con el esquema permitido.
6. **Control de SQL:** validación sintáctica/semántica y lista blanca de tablas, columnas, funciones y operaciones.
7. **Ejecución determinista:** DuckDB calcula los resultados sobre el CSV cargado y devuelve filas limitadas.
8. **Respuesta explicada:** tabla, SQL visible y síntesis redactada a partir de la tabla resultante; gráfico cuando sea compatible.
9. **Mensajes de excepción:** preguntas fuera de alcance, consultas bloqueadas, credenciales no configuradas, errores de API y dataset sin datos relevantes.

**No es imprescindible:** descarga de informes, asistente conversacional con memoria, múltiples archivos simultáneos o personalización de gráficos. Si el tiempo se ajusta, quedan fuera.

## 5. Fuera de alcance

- Login, roles, pagos y bases de datos persistentes.
- Datos de clientes o empresas reales; datasets exclusivamente sintéticos o despersonalizados y autorizados.
- RAG, agentes múltiples, fine-tuning, entrenamiento de modelos, predicción y causalidad.
- Integración con Meta Ads, Google Ads, CRM u otras APIs de terceros.
- Ingesta de Excel/PDF, unión de ficheros y esquema arbitrario de cualquier CSV.
- Aplicación móvil, React, microservicios, Kubernetes y sistemas distribuidos.
- Ejecución de Python generado por LLM o acceso libre del LLM al sistema de archivos.

## 6. Arquitectura propuesta

```text
              Usuario / navegador
                       │
                       ▼
                 Streamlit UI
                   ├───────> CSV sintético o CSV cargado
                   │                 │
                   │                 ▼
                   │          Data loader / validator
                   │                 │
                   │                 ▼
                   │           Pandas DataFrame
                   │                 │
                   │       ┌─────────┴─────────┐
                   │       ▼                   ▼
                   │  KPIs + Plotly       DuckDB en memoria
                   │                           ▲
                   ▼                           │
             Pregunta en español                │
                   │                           │
                   ▼                           │
              Servicio LLM                     │
                   │                           │
                   ▼                           │
          SQL estructurado (JSON)              │
                   │                           │
                   ▼                           │
          SQL validator (SQLGlot) ─────────────┘
                   │
                   ▼
             Resultado tabular
                   │
            ┌──────┴──────┐
            ▼             ▼
       Plotly opcional  Resumen factual con LLM
```

**Principios:** arquitectura monolítica modular; una única aplicación Streamlit; módulos independientes para carga, métricas, modelo, control SQL y ejecución. No introducir servicios adicionales sin necesidad demostrada.

## 7. Stack tecnológico

| Capa | Tecnología | Razón |
|---|---|---|
| UI y servidor | Python + Streamlit | Implementación y demo sencillas |
| Procesamiento | Pandas | Esquema pequeño y familiar |
| Motor analítico | DuckDB en memoria | SQL local sin infraestructura externa |
| IA | API de proveedor LLM configurable mediante variables de entorno | Generación de SQL e interpretación acotada |
| Análisis AST SQL | SQLGlot, dialecto DuckDB | Validación estructural antes de ejecutar |
| Gráficos | Plotly | Visualización integrada en Streamlit |
| Pruebas | Pytest | Verificación determinista |
| Calidad (opcional) | Ruff | Formato/linting simple |
| Dependencias | `pyproject.toml` y lockfile si se utiliza `uv` | Reproducibilidad |
| Repositorio | GitHub público | Entregable obligatorio |
| Publicación | Streamlit Community Cloud u otra plataforma viable | Facilitar evaluación y demo |

La elección del proveedor/modelo de IA se deja **configurable**. No fijar versiones, precios o modelos sin verificar su disponibilidad en el momento de desarrollo.

## 8. Estructura inicial del repositorio

```text
campaignlens-ai/
├── app.py
├── pyproject.toml
├── README.md
├── .env.example
├── .gitignore
├── .streamlit/
│   └── config.toml
├── src/
│   └── campaignlens/
│       ├── __init__.py
│       ├── config.py
│       ├── data_loader.py
│       ├── schema.py
│       ├── metrics.py
│       ├── db.py
│       ├── llm_client.py
│       ├── sql_validator.py
│       ├── analysis.py
│       └── charts.py
├── data/
│   └── demo_campaigns.csv
├── tests/
│   ├── test_data_loader.py
│   ├── test_metrics.py
│   ├── test_sql_validator.py
│   └── test_analysis.py
├── evaluation/
│   ├── questions.json
│   └── README.md
└── docs/
    ├── SPEC.md
    └── ARCHITECTURE.md
```

`slides` y enlace al vídeo se añadirán en la fase de entrega. Esta estructura es una propuesta inicial, no un compromiso de crear módulos vacíos.

## 9. Contrato de datos y definiciones de métricas

### 9.1 CSV canónico

Se admite inicialmente **un único formato** con estas columnas obligatorias:

| Columna | Tipo | Semántica |
|---|---|---|
| `date` | Fecha ISO `YYYY-MM-DD` | Día de la observación |
| `campaign` | Texto no vacío | Identificador descriptivo de campaña |
| `channel` | Texto no vacío | Canal publicitario |
| `impressions` | Entero ≥ 0 | Impresiones |
| `clicks` | Entero ≥ 0 | Clics |
| `spend` | Decimal ≥ 0 | Inversión en EUR |
| `leads` | Entero ≥ 0 | Registros/leads |
| `conversions` | Entero ≥ 0 | Conversiones finales atribuibles en el dataset |
| `revenue` | Decimal ≥ 0 | Ingresos atribuidos en EUR |

Se aceptan columnas adicionales, pero solo se exponen al LLM las del contrato v1; no se requiere mapeo de columnas. El fichero será UTF-8 CSV con cabecera, delimitador coma y punto como separador decimal. Tamaño máximo inicial: **10 MB**, configurable. Los registros con fecha o dato obligatorio inválido bloquean la carga y dan mensaje con número de fila/columna cuando sea posible.

**Advertencias, no reglas rígidas:** `clicks > impressions` o `conversions > leads` pueden señalar inconsistencias; no se rechazan automáticamente porque podrían responder a definiciones de atribución diferentes.

### 9.2 Fórmulas

Los indicadores agregados se calculan mediante **ratio de sumas** y no promedio de ratios por fila.

| Indicador | Fórmula | Convención |
|---|---|---|
| Impresiones | Σ impressions | Entero |
| Clics | Σ clicks | Entero |
| Inversión | Σ spend | EUR |
| Leads | Σ leads | Entero |
| Conversiones | Σ conversions | Entero |
| Ingresos | Σ revenue | EUR |
| CTR | Σclicks / Σimpressions | % |
| CPC | Σspend / Σclicks | EUR/clic |
| CPM | 1000·Σspend / Σimpressions | EUR/mil impresiones |
| CPL | Σspend / Σleads | EUR/lead |
| CPA | Σspend / Σconversions | EUR/conversión |
| Tasa clic→lead | Σleads / Σclicks | % |
| Tasa lead→conversión | Σconversions / Σleads | % |
| ROAS | Σrevenue / Σspend | Veces (`x`) |

Si el denominador es cero, se mostrará `N/D`, no `0`, infinito ni una tasa inventada. No mezclar divisas, ni inferir que la atribución del dataset representa causalidad. En el dashboard usar etiquetas explícitas, evitando la expresión ambigua «conversion rate».

### 9.3 Dataset de demostración

Generar un CSV sintético **reproducible con semilla fija**, varias campañas, varios canales y varias semanas/meses. Contendrá suficientes variaciones para contestar preguntas por periodo, canal y campaña; documentar que los datos son ficticios.

## 10. Pipeline LLM y política de respuestas

1. El usuario introduce una pregunta.
2. Se entrega al LLM un prompt de sistema con las definiciones de indicadores, una representación estrictamente acotada del esquema `campaigns(date, campaign, channel, ...)` y reglas de salida.
3. El LLM devuelve **JSON estructurado** con, al menos, `sql`, o una clasificación `out_of_scope` si no es posible contestar.
4. Se analiza SQL con SQLGlot usando el dialecto correspondiente; si no cumple las restricciones, se **rechaza** (no «limpiar» SQL peligroso hasta hacerlo ejecutable).
5. Se ejecuta la consulta validada con DuckDB sobre la tabla `campaigns` en memoria y se recupera como máximo un número reducido de filas.
6. La UI muestra la **consulta SQL**, tabla y gráfico si procede.
7. Una explicación final, si se usa LLM, recibe solamente la pregunta y **los resultados computados**; no puede inventar métricas o causas. Como alternativa, se muestran explicaciones deterministas cuando no es necesaria generación adicional.

**Privacidad:** en v1 no enviar el CSV completo ni filas originales al proveedor LLM. El esquema y la pregunta se envían para generar SQL; opcionalmente se transmiten resultados agregados limitados para redactar la explicación. Advertir al usuario de que el texto de la pregunta y dichos resultados pueden transmitirse al proveedor configurado. No prometer confidencialidad absoluta ni cumplimiento normativo sin evaluación específica.

**Gestión de errores:** si falla la API, no hay credencial, la respuesta no es JSON válido o SQL no supera el validador, el sistema muestra un mensaje explícito y no presenta cifras no ejecutadas.

## 11. Seguridad y riesgos

**Controles mínimos obligatorios del diseño (decisión interna, no exigencia expresa de BIG school):**

- SQLGlot: aceptar **una única consulta** SQL de lectura sobre `campaigns`; denegar DDL/DML, comandos de administración y varias sentencias.
- Bloquear acceso a ficheros, URL, extensiones, funciones de lectura/escritura externa y tablas que no sean `campaigns` (por AST + lista blanca conservadora de funciones).
- Restringir columnas y operadores según el contrato, y limitar filas de salida. No basta con buscar cadenas `DROP`/`DELETE` ni únicamente comprobar que comienza por `SELECT`.
- En DuckDB, operar únicamente con datos cargados en memoria y limitar consumo de recursos cuando sea posible. Los límites de memoria o tiempo **no equivalen a un sandbox de seguridad**; para uso multiusuario o con datos sensibles sería necesario aislar la ejecución de consultas en procesos/entornos con recursos controlados.
- Credenciales por variables de entorno/secrets del despliegue; `.env` fuera de Git; `.env.example` sin valores reales.
- No registrar contenido completo de los CSV ni secretos. No ofrecer persistencia deliberada de archivos de usuario.
- La aplicación demo con clave del servidor puede generar costes por uso público: establecer cuotas/límites del proveedor y una estrategia de acceso o de desactivación de la función IA cuando proceda.
- Tratar preguntas, nombres de columnas y datos como **entrada no fiable**: pueden incluir intentos de prompt injection. Mantener controles deterministas fuera del LLM.

Para este TFM se utilizarán **datos sintéticos**, reduciendo la exposición de información empresarial o personal.

## 12. Pruebas y evaluación

### 12.1 Pruebas automáticas (prioridad P0)

- Parser CSV: entrada válida, columnas ausentes, fecha incorrecta, nulos, negativos, fichero vacío y archivo de tamaño superior al máximo.
- Métricas: totales, ratios de sumas y división por cero.
- Validador SQL: `SELECT` agregado válido; rechazo de `DROP`, `INSERT`, `COPY`, `ATTACH`, múltiples sentencias, función externa y tabla no permitida; manejo de CTEs y subconsultas sin eludir controles.
- Ejecución de consulta: resultado reproducible con fixture CSV.
- Servicio LLM: simulación (`fake`/mock), sin dependencia de API real en los tests de CI.

### 12.2 Evaluación reproducible (P1, alta relación valor/esfuerzo)

Crear entre **15 y 20 preguntas** con respuesta correcta definida sobre el dataset sintético. Comparar resultados de consulta con un valor esperado obtenido por consulta de referencia o cálculo determinista. Las consultas SQL no tienen por qué ser idénticas si devuelven el resultado correcto.

Métricas de evaluación:

- `execution_success_rate`: proporción de preguntas con consulta válida y ejecutada sin errores.
- `answer_accuracy`: proporción de preguntas cuya salida coincide con el resultado esperado bajo la tolerancia documentada.
- Latencia y coste aproximado por consulta, únicamente si se pueden medir de manera fiable.

**No anticipar resultados:** no declarar porcentajes de precisión hasta ejecutar efectivamente el benchmark, registrar modelo, fecha, configuración y versión de dataset.

**CI/CD:** GitHub Actions con tests y linting es una mejora opcional de bajo coste, no criterio obligatorio extraído del PDF.

## 13. Publicación y entregables

### 13.1 Despliegue

Objetivo: desplegar una demo en plataforma adecuada para Streamlit, con dataset sintético precargable y credenciales almacenadas como secretos. Documentar cómo se ejecuta localmente sin desplegar. El despliegue es **recomendado** por las instrucciones recibidas; aun así, se prioriza por su valor práctico.

### 13.2 Entregables conforme al PDF

- **README.md completo:** descripción, stack, instalación y ejecución, estructura, funcionalidades y credenciales de prueba **solo si existe login** (el MVP no tendrá login).
- **Repositorio GitHub público**. Si se optase por privado, documentar justificación y gestionar el permiso requerido por BIG school.
- **URL de la demo**, si el despliegue se consigue; enlazarla desde README.
- **Slides**: presentar necesidad, propuesta, arquitectura, demo, controles y resultados de evaluación medidos.
- **Vídeo narrado por el alumno con captura de pantalla obligatoria**; mostrar rostro es opcional. Publicar en medio accesible y enlazarlo desde README.
- **Formulario de entrega:** nombre completo, email de inscripción, URL GitHub, URL de despliegue si procede, URL slides, URL vídeo y usuario/contraseña si hubiera login.

**Pendiente externo:** confirmar la fecha real de entrega; el documento facilitado contiene `20/07/2026`, fecha ya vencida.

## 14. Definition of Done (DoD)

No se declarará terminado el proyecto hasta poder demostrar:

- [ ] Una persona puede ejecutar el proyecto desde un clon siguiendo exclusivamente el README.
- [ ] El CSV sintético funciona y el dataset cargado se valida correctamente.
- [ ] Los KPIs de dashboard se han contrastado con un cálculo independiente.
- [ ] Al menos cinco consultas analíticas de ejemplo se responden desde SQL ejecutado (no números generados por el modelo).
- [ ] SQL y resultados son visibles y se rechazan consultas fuera de política.
- [ ] La aplicación trata correctamente los errores de API y datos inválidos.
- [ ] Tests automatizados relevantes pasan en una ejecución limpia.
- [ ] No hay claves ni información sensible en el repositorio.
- [ ] Existe un README completo y coherente con las instrucciones reales.
- [ ] La demo está desplegada, si resulta viable, y la URL está documentada.
- [ ] Están terminadas y accesibles las slides y el vídeo con captura de pantalla.
- [ ] Están preparadas las URLs/datos exigidos por el formulario.
- [ ] Se ha comprobado y documentado el plazo real de la edición.

## 15. Roadmap de implementación con Codex

| Fase | Resultado verificable | Condición para pasar |
|---|---|---|
| F0 — Fundación | `pyproject.toml`, estructura, CSV demo, README inicial, pruebas de entorno | La app mínima arranca y pytest pasa |
| F1 — Datos | Ingesta, validación, KPI y dashboard | Métricas corroboradas con fixture |
| F2 — IA analítica | LLM → SQL → validador → DuckDB → tabla | Preguntas de muestra devuelven cálculos reales |
| F3 — Producto | Gráficos, explicación, manejo de excepciones y UX | Demo completa de principio a fin |
| F4 — Calidad | Pruebas, benchmark pequeño, revisión de seguridad | Tests y evaluación reproducibles |
| F5 — Entrega | Deploy, README final, slides, vídeo y enlaces | DoD completo |

**Regla de gestión:** no avanzar hacia extras mientras existan incidencias P0; reducir alcance P1 antes que sacrificar reproducibilidad, seguridad básica, documentación o entregables oficiales.

## 16. Riesgos y decisiones pendientes

1. **Fecha oficial:** confirmar plazo y condiciones de revisión de la edición.
2. **API del LLM:** verificar proveedor, modelo, disponibilidad, coste y límites en el momento del desarrollo.
3. **Política de despliegue:** no exponer una API de pago sin cuota/límite de gasto, ni subir datos empresariales.
4. **Seguridad SQL:** el AST y la lista blanca mitigan riesgos, pero la ejecución en el mismo proceso no constituye aislamiento fuerte; no comercializar la demo como entorno seguro para datos sensibles.
5. **Evaluación:** diseñar las preguntas y el dataset antes de medir para evitar seleccionar únicamente ejemplos favorables.

---

**Estado del documento:** v1.0 aprobable como base de ejecución; debe actualizarse ante cambios solicitados expresamente por la escuela o hallazgos de la implementación.
