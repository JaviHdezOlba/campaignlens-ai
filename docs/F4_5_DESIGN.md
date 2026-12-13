# CampaignLens AI · Diseño de la experiencia visual

**Registro histórico del diseño F4.5.** Las propuestas y observaciones iniciales corresponden a la auditoría F4.5A en `feat/f4-5-design`, commit `ac0ecdeb81bfe056c96be7dea19000e7a6a689f2`. Los cierres de cada iteración recogen las decisiones aplicadas. El alcance vigente está en la [especificación](SPEC.md) y el [README](../README.md).

**Nota sobre el boceto histórico.** El rótulo de tráfico de aquel diseño se refiere a impresiones y clics. El CSV no permite medir audiencia única. La [arquitectura actual](ARCHITECTURE.md#de-la-pregunta-al-resultado) describe cómo se ordenan los gráficos de consultas.

## 1. Auditoría UX/UI

| Observación en la versión auditada | Consecuencia para el usuario | Decisión de diseño |
|---|---|---|
| El nombre, la descripción y el cargador ocupan espacio vertical antes de la navegación. El cargador sigue visible con un dataset validado. | Se tarda en llegar a los KPI y cambiar de fuente compite con la lectura diaria. | Reservar la barra lateral para identidad y navegación. Mantener el origen y el periodo en una cabecera compacta con un control de gestión siempre accesible. |
| Se usan pestañas después del bloque de datos y se renderizan ambos cuerpos en cada ejecución del script. | El cambio de contexto pierde visibilidad cuando la página crece. Si se separan las vistas, contadores y pruebas basados en la presencia simultánea dejan de describir la pantalla. | Mostrar una sección por vez dentro del mismo script. Preservar el contexto activo y el borrador al navegar. |
| Los 14 KPI usan tarjetas del mismo peso. CTR y ROAS quedan separados. | Es difícil leer de un vistazo inversión, ingresos, eficiencia de retorno y respuesta del tráfico. | Crear una primera fila con inversión, ingresos, ROAS y CTR. Agrupar el resto por la tarea a la que sirve. |
| Las tarjetas ya usan una cuadrícula adaptable. Los gráficos tienen dos columnas fijas de igual proporción hasta que Streamlit las apila. | En anchos intermedios pueden quedar gráficos estrechos. Los nombres de canal compiten con el espacio del eje horizontal. | Usar envoltura por ancho útil para ambas tarjetas de gráficos y barras horizontales para inversión por canal. |
| La consulta independiente ya tiene ejemplos, botón y explicación determinista. La entrada es de una línea y el resultado vive más abajo en el mismo flujo. | Las preguntas con periodos o filtros largos son difíciles de revisar. Cuesta distinguir un borrador de la pregunta que se ejecutó. | Usar un compositor multilínea y una zona de resultado que identifique la pregunta enviada y el dataset asociado. |
| Los estados existen como alertas, mensajes y `st.spinner`. La falta de clave deshabilita la IA y el CSV inválido detiene la vista. | El siguiente paso debe ser evidente sin dejar a la persona buscando el cargador o interpretando un fallo como un dato. | Mostrar mensajes junto a la acción que los resuelve. Conservar navegación y gestión de datos si falta el conjunto o falla su validación. |
| La sesión usa la fuente y el SHA-256 del contenido y guarda el resultado con la pregunta. El nombre del archivo no determina su identidad. | Una navegación condicional puede eliminar widgets del árbol y perder el borrador o el archivo si se monta en la vista equivocada. | Mantener el cargador común a ambas secciones, conservar las claves y verificar la persistencia de los widgets de IA. |

Hallazgos obtenidos al revisar el `app.py` de la base y ejecutar las pruebas de Streamlit. La auditoría inicial describe el código y el árbol de AppTest. El cierre recoge por separado la comprobación en navegador de F4.5B.

## 2. Dirección visual

**CampaignLens AI — Premium Analytics Workspace** define la dirección del producto. En la aplicación, la barra lateral muestra **CampaignLens AI** como marca tipográfica. El título principal identifica el trabajo activo, «Resumen» o «Consultas con IA». Una frase funcional en cada vista explica qué se puede hacer allí. El descriptor de la dirección visual queda en esta especificación.

La superficie principal es luminosa, con navegación navy y acciones índigo. El orden de lectura es **datos activos → cifras → detalle**. La calidad se apoya en alineación, contraste y diferencias de jerarquía. Las tarjetas evitan degradados, iconos por métrica, sombras repetidas y tendencias sin periodo de referencia.

## 3. Sistema de diseño

| Token | Valor | Aplicación |
|---|---|---|
| Navegación / texto principal | `#111F39` | Fondo de la barra lateral y títulos, valores principales y cuerpo en superficies claras. |
| Fondo / superficie | `#F3F6FB` / `#FFFFFF` | Lienzo y tarjetas. Blanco en campos, tabla y papel del gráfico. En tarjetas con fondo explícito, limitar la regla al contenedor con clave. |
| Texto secundario | `#526177` | Metadatos, ayudas y ejes. El `#69788F` inicial da 4,14:1 sobre el lienzo y se oscurece para texto normal. |
| Acción principal / serie índigo | `#3454C5` / `#456BF4` | Acción y foco en el área clara, línea temporal en Plotly y selección nativa de la barra lateral. |
| Serie teal / acento claro | `#087E74` / `#16A99B` | Barras de canal en la variante oscura. El teal inicial se reserva para un acento sobre navy, con texto si indica un estado. |
| Superficie lateral / texto / enlace | `#1C2C49` / `#E8EEF9` / `#AEC3FF` | Superficie secundaria y texto de navegación. `#B9C9E2` para metadatos sobre navy. |
| Borde funcional claro / lateral | `#77859B` / `#6C83A8` | Identificar controles sobre sus fondos. Mantener los anillos de foco nativos. |
| Separador neutro | `#DCE4EF` | Rejilla de gráficos, cabeceras de tabla y divisiones decorativas. |
| Éxito | `#126652` sobre `#E5F6F0` | Confirmación de validación del CSV. |
| Información | `#254195` sobre `#EAF0FF` | Sin consulta, resultado vacío, fuera de alcance o IA sin configurar. |
| Advertencia | `#785000` sobre `#FFF3D6` | Calidad del CSV o pregunta vacía. |
| Error | `#972B39` sobre `#FDECEF` | Validación de datos y fallo controlado de consulta. |

**Contraste de los tokens.** El texto secundario da 5,81:1 sobre el lienzo. El blanco sobre el botón principal da 6,52:1 y el texto lateral sobre navy, 14,10:1. El borde funcional da 3,45:1 sobre el lienzo. Las combinaciones de texto y fondo de los cuatro estados van de 6,16:1 a 8,11:1. Son cálculos sRGB sobre colores sólidos. La aplicación final debe comprobar los colores efectivos, incluidas las transparencias de foco, controles deshabilitados y alertas nativas. [WCAG 2.2](https://www.w3.org/TR/WCAG22/) · [Colores y bordes de Streamlit](https://docs.streamlit.io/develop/concepts/configuration/theming-customize-colors-and-borders)

| Elemento | Especificación |
|---|---|
| Tipografía | `font = "sans serif"` y `codeFont = "monospace"`, fuentes nativas sin descarga externa. Base 16 px. Escala H1–H6 de 36, 24, 18, 16, 14 y 13 px. Pesos 700 para H1, 650 para H2–H3, 600 para H4–H6 y 400 para cuerpo. Los metadatos usan texto secundario. |
| Valores y jerarquía | `metricValueFontSize = "1.625rem"` y `metricValueFontWeight = 650` globales. La prioridad de los cuatro KPI se expresa con posición, tarjeta individual y más espacio. Las métricas secundarias comparten bloques con subtítulo. La cifra se formatea con `format_value`. |
| Ritmo y forma | Escala de espacio de 4, 8, 16, 24 y 32 px a tamaño base. Usar `gap="small"` en cuadrículas, `"medium"` entre secciones amplias y `"xsmall"` entre elementos de una etiqueta o acción. Tarjetas de radio 12 px, botones de 8 px, borde de 1 px y sombra cero en superficies persistentes. Se conserva la elevación nativa del popover. |
| Iconografía | Material Symbols nativos junto a acciones con nombre visible. `:material/dataset:` en gestión de datos y `:material/play_arrow:` en ejecución. La fuente sintética se identifica con texto. Los iconos de alertas acompañan su mensaje. |
| Marca | Logotipo tipográfico acompañado de una firma de tres barras geométricas CSS, excluida del árbol accesible. Mantener `page_title="CampaignLens AI"` y el icono de monitorización de la pestaña del navegador. |

## 4. Arquitectura de información y estado

1. **Barra lateral compartida.** Marca y `st.radio("Sección", ...)` vertical con clave `workspace_view`. Opciones «Resumen» y «Consultas con IA». «Resumen» es la inicial. `st.set_page_config` conserva el ancho amplio y usa `initial_sidebar_state="auto"`. La navegación conserva el botón nativo para abrir el lateral en pantallas estrechas.
2. **Cabecera común.** H1 de la sección activa y `st.popover("Gestionar datos", key="dataset_controls")`, en un `st.container(horizontal=True, wrap=True)`. A continuación se muestran fuente, fechas, registros, campañas y canales cuando el dataset es válido. En la demo aparece la etiqueta textual «Datos sintéticos». Usar el nombre del archivo como texto plano.
3. **Gestión de datos.** Un solo `st.file_uploader` con `campaign_csv`, montado en el popover en cada rerun e independiente de la vista. Mantiene tipo CSV, UTF-8 y límite de 10 MiB en configuración y cargador. Conserva los botones `use_demo` y `use_upload`, que mantienen el cambio de fuente actual. Cargar otro CSV lo selecciona. Si se elimina la carga, se usa la demo si se había seleccionado o se vuelve al estado sin datos. La validación y sus avisos se muestran como parte de la cabecera, accesibles aunque el popover esté cerrado.
4. **Cuerpo de una vista.** Renderizar solo la sección seleccionada. La barra lateral y el control de datos se montan antes de cualquier parada por error o ausencia de dataset. En Resumen se renderizan KPI, gráficos y datos originales. En Consultas con IA se renderizan compositor y resultado. Se conserva un único `app.py` como entrada de Streamlit y un solo flujo de validación, consultas y ejecución. El cambio de vista no requiere recargar la página ni añadir rutas.

| Estado / clave | Regla de transición |
|---|---|
| `campaign_csv`, `use_demo`, `use_upload`, `dataset_source`, `demo_selected` | Conservar claves y precedencia. El cargador no depende de la vista ni del estado abierto del popover. No asignar el valor del widget mediante `session_state`. |
| `dataset_id` | Mantener `(fuente, SHA-256 de los bytes)`. Un archivo de igual nombre con bytes distintos invalida el resultado anterior. También lo hacen el cambio de fuente, un CSV inválido y la retirada del dataset activo. |
| `analysis_question` y `analysis_example` | Conservar las claves. Pasar `persist_state="session"` a `st.text_area` y `st.pills` para recuperar borrador y ejemplo al volver a IA. El callback del ejemplo solo rellena el borrador antes del rerun. Mantener `max_chars=MAX_QUESTION_LENGTH` en el área de texto y aplicar `.strip()` al ejecutar. |
| `run_analysis` | Único disparador de `analyze_question()`, con dataset válido, clave configurada y pregunta no vacía. La carga, el cambio de vista, los ejemplos, los reruns y la inspección no disparan consultas. Mantener ejecución síncrona y el pipeline existente. |
| `last_analysis` | Conservar un único `(dataset_id, pregunta_enviada, resultado)`. Mostrarlo solo si el dataset y la pregunta actual normalizada coinciden. Ocultar el resultado al editar. Recuperarlo si se vuelve a la misma pregunta con el mismo conjunto y sin haber enviado otra. |
| `show_original` | Mantener la clave, usar persistencia de sesión cuando el resultado sigue siendo el mismo y reiniciar a `False` antes de montar el widget para una nueva consulta. Reiniciar al invalidar el dataset. El cambio de representación no ejecuta SQL. |

El estado de navegación y del borrador es local a la sesión. No vincular preguntas, nombres de archivo ni resultados a los parámetros de URL. [Ciclo de vida de widgets de Streamlit](https://docs.streamlit.io/develop/concepts/architecture/widget-behavior)

## 5. Wireframes y estados

### Resumen con datos

```text
Barra lateral         Área principal
CampaignLens AI       Resumen                             [Gestionar datos]
● Resumen             <origen> · <periodo> · <registros> · <campañas> · <canales>
○ Consultas con IA    <avisos de calidad si corresponden>

                      [ Inversión ] [ Ingresos ] [ ROAS ] [ CTR ]
                      [ Inversión diaria en el tiempo ] [ Inversión por canal ]

                      Alcance y coste de tráfico
                      [ Impresiones ] [ Clics ] [ Coste por clic ] [ Coste por mil impresiones ]
                      Captación y conversión
                      [ Leads ] [ Conversiones ] [ CPL ] [ CPA ] [ Clic a lead ] [ Lead a conversión ]
                      N/D indica un valor indefinido.  [Cómo se calculan los ratios ▸]

                      [ Datos originales del CSV ▸ ]
```

Inversión, ingresos, ROAS y CTR ocupan la fila de lectura rápida. Los gráficos aparecen inmediatamente después para ofrecer contexto visual en la primera pantalla de escritorio. Los otros diez indicadores conservan etiquetas y valores de `METRICS`. En las tarjetas de coste, la etiqueta identifica el denominador completo y el valor lleva el símbolo €. SQL conserva su presentación por unidad. El `st.expander` de definiciones explica los cocientes de sumas y el factor del CPM.

### Consultas con IA

```text
Barra lateral         Área principal
CampaignLens AI       Consultas con IA                    [Gestionar datos]
○ Resumen             <mismo origen y periodo del resumen>
● Consultas con IA
                      [ Escribe una pregunta sobre inversión o rendimiento.
                        Preguntas de ejemplo [ejemplo] [ejemplo] [ejemplo]
                        Pregunta sobre las campañas
                        [ área de texto multilínea                           ]
                        OpenAI recibe tu pregunta. Evita incluir datos sensibles.
                        [ Ejecutar consulta ]                                 ]

                      Resultado del análisis
                      <pregunta que se ejecutó> · <origen y periodo consultados>
                      <explicación determinista o mensaje de estado>
                      [Ver valores originales]    <número de filas devueltas>
                      [ Tabla de resultados                           ]
                      [ Gráfico, si procede                          ]
                      [ SQL generado ▸ ]
```

Los ejemplos son los de `EXAMPLE_QUESTIONS`. Las etiquetas «Mayor inversión por campaña», «Mejor CTR por canal» e «Inversión de enero de 2026» caben en móvil y al seleccionarlas aparece la pregunta completa en el editor. Un `st.text_area` de unos 104 px admite preguntas con varias condiciones o periodos. `st.button` de tipo primario conserva «Ejecutar consulta». La indicación de privacidad queda junto a la acción y explica que el CSV y los resultados se procesan localmente. La pregunta enviada se muestra como texto plano. El detalle técnico usa `st.code(language="sql")`.

| Estado | Qué ve la persona y qué puede hacer |
|---|---|
| Inicio sin dataset | Cabecera y «Gestionar datos» visibles. Tarjeta «Añade tus datos de campaña» con acceso directo a la demostración mediante `start_demo`. Sin cifras ni tablas de ejemplo. |
| Validación de CSV | Tras la carga se muestran origen, periodo y recuentos con confirmación. Si hay observaciones de consistencia, se indica el texto actual de `get_data_quality_warnings()` junto al contexto. |
| CSV inválido o ilegible | Error «No se pudo cargar el CSV» con detalle controlado de la validación y «Gestionar datos» disponible para reemplazarlo o pasar a la demo. Se retiran cifras y resultados anteriores. |
| IA sin configurar | Aviso «Las consultas con IA requieren configurar `OPENAI_API_KEY` en el servidor». Ejemplos, campo y botón deshabilitados. El Resumen y el CSV siguen disponibles. Un resultado válido de la sesión puede seguir visible si coincide con la pregunta y la fuente. |
| IA disponible y sin resultado | Compositor y ejemplos habilitados. La zona de resultado permanece vacía hasta la primera ejecución. Pregunta en blanco al pulsar → advertencia junto al control, sin llamada. |
| Ejecutando | Reservar una única zona debajo del compositor con `st.empty()`. Al enviar, reemplazar allí el resultado visible por `st.spinner("Generando SQL y consultando el conjunto activo…", show_time=True)`. Usar el mismo espacio para mostrar el resultado final. Evitar porcentajes o pasos simulados y controles de cancelación sin respaldo. |
| Éxito | Mostrar primero pregunta y explicación de `explain_result()`, aunque sea neutra. Después, número de filas devueltas y conmutador de formato, tabla, gráfico compatible y SQL plegado. La etiqueta «Filas devueltas» usa `len(result.rows)`. El contexto del CSV tiene su propio recuento en la cabecera. |
| Resultado vacío | Estado informativo «La consulta no devolvió filas». Conservar cabeceras si DuckDB las entregó y mantener SQL disponible. No dibujar gráfico ni mostrar un total cero por inferencia. |
| Fuera de alcance | Mostrar el mensaje actual sobre el alcance del CSV bajo la pregunta enviada. Permitir reformular. Sin tabla, gráfico ni SQL. |
| Error de generación / validación / ejecución | Usar `st.error` con el mensaje controlado de `AnalysisResult`. SQL ausente en generación y validación. En fallo de ejecución, si existe SQL, mostrarlo como propuesta cuya ejecución falló. Solo un nuevo envío explícito puede reintentar. |
| Edición o navegación | El resumen no pinta resultados de IA. Al volver, se recupera el borrador y aparece el último resultado solo si coincide. Si cambia el dataset, no reaparece el resultado anterior al restaurar la pregunta. |

## 6. Especificación de componentes

| Componente | Implementación en F4.5B |
|---|---|
| Contenedor del área de trabajo | `st.container(width=1440)` como ancho máximo de referencia y `width="stretch"` para sus secciones. El orden de los elementos coincide con el de lectura. Sin barra fija sobre los controles. |
| Contexto de datos | Contenedor con clave `dataset_context`. Texto de origen y recuentos con envoltura. La etiqueta de validación o de datos sintéticos permanece visible. Los errores se sitúan fuera del popover para que se vean aunque esté cerrado. |
| KPI principales | Cuatro `st.metric` dentro de contenedores con claves `kpi_primary_*` para sus superficies. `height="stretch"` en la métrica y altura de fila por contenido. Etiqueta y valor completos, con ayuda para CTR y ROAS. Si un valor extremo no cabe, prever texto nativo de lectura completa en la misma tarjeta. |
| KPI secundarios | Dos bloques con `st.subheader` y cuadrícula `st.grid(columns=4, min_column_width=160, gap="small")`. Mantener las etiquetas del catálogo. |
| Tarjetas de gráficos | `st.grid(columns=2, min_column_width=375, gap="small")` y un contenedor con clave por gráfico. Título fuera de Plotly. Altura de 294 px del gráfico en los dos originales para alinear las tarjetas. Los datos originales quedan disponibles para contrastar las cifras. |
| Tablas | `st.dataframe(width="stretch", hide_index=True)`, cabecera `#E6EDF7` con texto `#111F39`, borde claro y `row_height=34` como punto de partida. Altura automática hasta 8 filas y unos 360 px de altura con desplazamiento interno a partir de 9 filas. Claves `source_data` y `analysis_table`. Toda fila devuelta y toda columna permanecen accesibles. |
| Divulgación y valores originales | `st.expander("Datos originales del CSV", key="source_data_details")` para las columnas fuente y `st.expander("SQL generado", key="generated_sql")` para detalle técnico. `st.toggle("Ver valores originales", key="show_original")` sobre la tabla de resultados. Mantener el texto «N/D» para los valores ausentes. |
| Alertas y acciones | Componentes nativos con título si hace falta distinguir el tipo de error. Una acción principal por vista activa. Contexto y ayuda en texto de flujo, con envoltura en pantallas estrechas. |

Si el tema no da superficie blanca a una tarjeta, usar una hoja estática del proyecto con `st.html` y reglas acotadas a las clases públicas de las claves propias, como `.st-key-kpi_primary_spend`, `.st-key-dataset_context` y `.st-key-query_composer`. Solo ajustes de superficie, radio y espaciado. Las funciones de navegación, foco, ocultación y envoltura deben funcionar con el tema y los contenedores. Sin selectores `data-testid`, estilos sobre nodos internos, JavaScript o interpolación de contenidos de usuario. [Contenedores y clases por clave](https://docs.streamlit.io/develop/api-reference/layout/st.container)

## 7. Visualización y fidelidad de los datos

- **KPI.** `calculate_kpis()` se invoca sobre el dataset activo. Usar los seis totales y los ocho ratios actuales. CTR = clics / impresiones, CPC = inversión / clics, CPM = 1.000 × inversión / impresiones, CPL = inversión / leads, CPA = inversión / conversiones, clic a lead = leads / clics, lead a conversión = conversiones / leads y ROAS = ingresos / inversión. Cada término es una suma. `N/D` para resultados indefinidos. Sin periodos comparativos automáticos.
- **Inversión diaria.** Conservar `spend_over_time` y su suma por fecha en orden ascendente. Línea índigo de 2 px con marcadores discretos, sin suavizado ni fechas rellenadas. Mostrar fecha completa y euros en el detalle del punto. La densidad de marcas del eje puede disminuir al reducir el ancho.
- **Inversión por canal.** Conservar la agregación de `spend_by_channel`. Representar los mismos pares canal/inversión con barras horizontales teal, orden descendente desde arriba y eje cuantitativo con origen en cero. Aplicar una ordenación secundaria por canal si hay empate. Abreviar solo etiquetas de eje que comprometan la lectura y conservar el nombre completo y el importe en el tooltip. Una menor densidad de marcas no elimina barras.
- **Plotly compartido.** Superficie blanca, cuadrícula `#DCE4EF`, ejes `#526177`, sin leyenda redundante para una serie. Mantener el formato español de separadores y de valores. Usar `st.plotly_chart(width="stretch", alt=..., on_select="ignore")`. Evitar desplazamiento por rueda dentro del gráfico. Las unidades y el desglose se entienden sin depender del color ni del hover.
- **Gráfico de IA.** Mantener los criterios de `result_chart()`. Una dimensión temporal y una medida generan línea ordenada, sin unir nulos. Una categoría y una medida generan barras con origen en cero y orden determinista. Sin gráfico para una fila, esquema ambiguo, dimensiones repetidas, menos de dos valores definidos, más de 30 categorías o enteros que exceden la precisión segura del navegador. El orden de la tabla SQL sigue siendo el devuelto por DuckDB.
- **Resultados y explicaciones.** Reutilizar `present_result()`, `result_table()` y `explain_result()`. Las unidades dependen de la expresión SQL, con alias originales visibles y tratamiento existente de alias duplicados. Conservar formato español, `N/D`, fechas, valores sin redondeo y la protección de enteros grandes. El gráfico complementa la tabla y los valores originales siguen disponibles aunque el gráfico no se dibuje. No añadir una segunda llamada ni interpretar cifras fuera de lo devuelto. [Gráficos](../src/campaignlens/charts.py) · [Presentación](../src/campaignlens/presentation.py) · [Explicaciones](../src/campaignlens/explanations.py)

## 8. Responsive y accesibilidad

| Ancho útil del contenido | Disposición esperada |
|---|---|
| Desde ~808 px | Cuatro KPI clave y gráficos en paralelo. Compositor y tabla de IA en el mismo eje vertical. |
| ~396 a 807 px | Dos pares de KPI. Las figuras pasan de una a dos columnas a partir de unos 766 px útiles. Cabecera y metadatos pueden pasar de línea. Las cuadrículas secundarias ajustan su número de columnas al espacio. |
| Menos de ~396 px | KPI clave y gráficos en una columna. Las tarjetas reducen su altura en móvil. Pregunta, ejemplos e indicación de privacidad con envoltura. Acceso a los datos desde la cabecera aunque la navegación lateral esté plegada. Tablas anchas y SQL permiten desplazamiento interno. |

Los KPI principales usan dos pares en una cuadrícula exterior de dos columnas con `min_column_width=396` y en cada par una cuadrícula de dos con `min_column_width=190`, todas con `gap="small"`. Los umbrales son aproximados y se derivan de la anchura disponible en los contenedores. [Cuadrícula adaptable](https://docs.streamlit.io/develop/api-reference/layout/st.grid) · [Composición de layouts](https://docs.streamlit.io/develop/concepts/design/layouts-and-containers)

- Probar en navegador a 1.440, 1.024, 768, 390 y 320 px de viewport CSS, con lateral abierto y plegado donde proceda, texto ampliado al 200 % y reflujo equivalente a 320 px. Evitar desplazamiento horizontal de página. Admitirlo solo donde la estructura lo requiera, por ejemplo una tabla ancha.
- Mantener un H1 en el área principal y niveles consecutivos en secciones y tarjetas. Etiquetas explícitas para navegación, archivo, ejemplos, pregunta y conmutador. Mantener la navegación por teclado nativa. Verificar secuencia de Tab, activación por teclado, cierre del popover y foco visible tras navegar y al mostrar un error.
- Validar contraste AA de texto y contraste 3:1 para límites de controles, foco e información gráfica relevante. Mínimo 24 × 24 px para objetivos interactivos, con objetivo de 44 px en acciones principales cuando lo permita el control nativo. Acompañar cada estado con texto.
- Dar `alt` específico a tablas y gráficos. Identificar serie, unidad y propósito mediante título, ejes y texto, sin depender de un tooltip. Para resultados de IA, la tabla ya ofrece el dato del gráfico. En Resumen, mantener los datos fuente accesibles y usar una descripción breve y verificable de cada visualización. Comprobar con lector de pantalla el nombre y la navegación de las tablas. La cuadrícula interactiva y Plotly requieren revisión con el navegador y tecnologías de asistencia. [WCAG 2.2](https://www.w3.org/TR/WCAG22/) · [Reflujo](https://www.w3.org/WAI/WCAG22/Understanding/reflow)

## 9. Capacidades verificadas de Streamlit

La versión local es **Streamlit 1.68.0**. Se comprobaron firmas y claves de tema en el entorno instalado y se contrastaron con la documentación oficial. Se verificó en una prueba aislada con AppTest la cuadrícula anidada, el archivo montado dentro de un popover común, el ejemplo que rellena un área de texto y la persistencia del borrador y del conmutador tras navegar. La prueba utilizó datos sintéticos y se ejecutó sin servidor ni proveedor.

| Capacidad o límite | Decisión |
|---|---|
| `[theme]` y `[theme.sidebar]` | Configurar luz en el área principal y navy en el lateral mediante fondos, texto, primario, fuente, bordes y radios. Dar valores explícitos a ambas superficies del lateral. Usar `showWidgetBorder=true`, colores de cabecera de tabla y tamaños de encabezados. Una configuración fija evita requerir otra combinación de colores sin validar. |
| Estados de tema y fuente de valores | Mapear pares de estado mediante `green*`, `blue*`, `yellow*` y `red*` admitidos en el tema y verificar el estilo que usa cada alerta. `metricValueFontSize` y `metricValueFontWeight` son globales. La diferencia de prioridad se resuelve con composición. |
| `st.grid`, `st.container` y `st.columns` | La cuadrícula envuelve por ancho del contenedor. Los contenedores horizontales permiten que controles y texto pasen de línea. No hay un breakpoint de producto calculado desde el servidor. |
| `st.popover` y `st.expander` | Con comportamiento nativo por defecto, sus contenidos se declaran incluso cerrados. No condicionar el cargador a la apertura. Mantener los detalles colapsados por defecto. No confundir cierre visual con ahorro de ejecución. |
| `persist_state` y callbacks | Está disponible en `st.text_area`, `st.pills` y `st.toggle`. El cargador no admite esa persistencia, por eso vive en la estructura común. El callback del ejemplo se ejecuta antes del rerun y nunca llama al proveedor. |
| Tabla y gráfico | `st.dataframe` y `st.plotly_chart` admiten `alt` y ancho adaptable. Mantener `result_table()` y su estrategia para Styler, columnas grandes y representación original. Una tabla con desplazamiento interno no debe ensanchar el documento. |

Referencias de API comprobadas. [Configuración del tema](https://docs.streamlit.io/develop/api-reference/configuration/config.toml) · [Popover](https://docs.streamlit.io/develop/api-reference/layout/st.popover) · [Área de texto](https://docs.streamlit.io/develop/api-reference/widgets/st.text_area) · [Tabla](https://docs.streamlit.io/develop/api-reference/data/st.dataframe) · [Plotly](https://docs.streamlit.io/develop/api-reference/charts/st.plotly_chart)

## 10. Migración de la interfaz y riesgos

### Correspondencia con `app.py`

| Elemento actual | Destino en el diseño |
|---|---|
| `set_page_config`, `title`, `caption` | Mantener título del navegador e icono. Marca en el lateral y H1 de la sección en el área de trabajo. |
| Bloque Datos, `campaign_csv`, `select_uploaded_csv` | Popover compartido «Gestionar datos», con el mismo widget y callback. |
| Botones `use_demo` y `use_upload` | Acciones del popover. Demo siempre accesible y CSV cargado cuando corresponde. |
| `dataset_source`, `demo_selected`, `dataset_id`, carga y guardas | Bloque común anterior a ambas vistas. Igual precedencia, validación e invalidación. |
| Etiqueta de demo, nombre CSV, confirmación, fechas, recuentos y avisos | Tarjeta de contexto común. Etiqueta «Datos sintéticos» y alertas cerca del origen. |
| Estado inicial sin datos y excepción de carga | Estado en el área principal con navegación y gestor visibles. |
| `main_tabs` | selector `workspace_view` de dos opciones en el lateral. |
| Indicadores y `KPI_GROUPS` | Cuatro KPI prioritarios y dos grupos secundarios en el Resumen. |
| Texto de ratios y `N/D` | Ayuda breve junto a los indicadores y definiciones en un desplegable. |
| `spend_over_time` y `spend_by_channel` | Dos tarjetas Plotly, en paralelo o apiladas según el ancho, con los mismos datos. |
| «Datos originales del CSV» | Desplegable al final del Resumen. |
| «Consultas con IA», aviso de privacidad y estado sin API key | Introducción, aviso junto al envío y estado de disponibilidad del compositor. |
| `analysis_example` y `use_example` | Ejemplos del compositor, conservando lista, clave y callback. |
| `analysis_question` | Área multilínea con la misma clave, mismo límite y persistencia de sesión. |
| `run_analysis`, advertencia de pregunta vacía y spinner | Botón del compositor, aviso local y estado transitorio en el área de resultados. |
| `last_analysis`, explicación y mensajes | Resultado ligado a pregunta y dataset. Estados estables en rerun y al volver a IA. |
| `show_original`, tabla de resultado y gráfico automático | Conmutador y tabla `analysis_table` seguidos del gráfico solo cuando procede. |
| «SQL generado» | Desplegable técnico al final del resultado. |

### Pruebas que dependen de la interfaz

| Prueba actual | Dependencia visible | Migración sin perder cobertura |
|---|---|---|
| `test_app.py::test_dashboard_runs_without_openai_key` | `button[0]` para demo, `button[-1]` deshabilitado, mensaje `OPENAI_API_KEY`, 14 métricas y 2 gráficos en el mismo árbol. | Cargar con `use_demo`. Afirmar 14 métricas y 2 gráficos en Resumen. Navegar a IA y comprobar alerta y `run_analysis` deshabilitado. Verificar que el SDK mock sigue sin invocarse. |
| `test_app.py::test_example_prefills_and_only_submit_runs_the_mocked_query` | `pills[0]`, `text_input`, posición del botón, de la tabla, del desplegable y del bloque de código. | Seleccionar IA y buscar claves `analysis_example`, `analysis_question` en `text_area`, `run_analysis` y `analysis_table`. Comprobar 840 filas contadas, `undefined=None`, `N/D`, contenido SQL y una sola llamada tras rerun. |
| `test_app.py::test_provider_failure_keeps_the_dashboard_available` | El panel IA y las métricas coexisten en el árbol, error visible y conteo de tablas. | Afirmar el error y ausencia de tabla de IA. Volver a Resumen para comprobar sus 14 métricas y la tabla de origen, sin llamada adicional. |
| `test_f3_app.py::test_result_survives_reruns_and_tracks_question` | `app.text`, bytes del Styler y posiciones de tabla/código, dos gráficos del resumen presentes en el mismo árbol, `text_input` y toggle. | Mantener pruebas de «Brand - Search», «59.450,79 €» y valor original. Comprobar que el ranking sin gráfico tiene cero gráficos de IA. Probar rerun y vuelta a la vista, edición y cambio de ejemplo sin repetir llamada. Confirmar que no reaparece SQL para otra pregunta. |
| `test_f3_app.py::test_switching_files_with_the_same_name_invalidates_result` | `file_uploader[0]`, mensaje «2 registros»/«840 registros», tabla por posición y conteos de ambas vistas. | Usar el cargador por clave o validar su clave si AppTest expone el componente genérico. Comprobar contexto y tabla por destino, y navegar para verificar los 14 KPI y las dos figuras. Mantener archivos de igual nombre con bytes diferentes, el total de 250 € y el recuento de llamadas. |
| `test_f3_app.py::test_invalid_upload_clears_previous_result_without_calling_the_provider` | Error «Error de validación» con `impressions`, ausencia de código/métricas, recuperación con `use_demo`. | Afirmar el campo y el detalle del error aunque cambie su encabezado. Probar que ambas vistas bloquean salida con CSV inválido. Recuperar la demo, verificar datos y ausencia del análisis antiguo. |
| `test_f3_app.py::test_out_of_scope_stays_visible_without_repeating_request` | «fuera del alcance» en `app.info`, una tabla de origen y 14 métricas junto al resultado. | Mantener mensaje, ausencia de tabla/SQL de IA y una sola invocación. Verificar persistencia tras rerun y navegación y comprobar el dashboard en su vista. |
| `test_f3_app.py::test_multirow_result_has_table_and_chart` | Tres gráficos en total y 11 filas de última tabla. | Comprobar un gráfico de IA y 11 filas de su tabla. Verificar los dos gráficos del Resumen por separado y que la petición se realiza una sola vez. |

Las pruebas `test_charts.py` comprueban los importes agregados y el eje de canal. La prueba de barras horizontales comprueba cantidades, categorías, orientación y origen del eje. `test_presentation.py` conserva la cobertura de alias, formato, valores originales, explicación y elegibilidad del gráfico. Las pruebas de interfaz impiden instanciar el SDK real. Las tablas de solo lectura no exponen su clave en AppTest 1.68. Se comprueba la tabla dentro de su vista por su cardinalidad, esquema y datos, conservando las claves en la aplicación. Para los widgets, se conservan selectores por clave.

Agregar cobertura en F4.5B para volver a IA con borrador y resultado, conservar el CSV mientras cambia la navegación, limitar el envío a un clic explícito y distinguir vacío, fuera de alcance, error de validación SQL y error de ejecución. Verificar también que la ausencia de widget de IA en Resumen no invalida un resultado legítimo.

| Riesgo | Mitigación y comprobación |
|---|---|
| Widgets desmontados o contenido obsoleto | Mantener estructura común y persistencia solo en inputs de IA. Probar navegación, cambio de archivo con mismo nombre, retirada y recuperación de demo. |
| Reruns, resultados antiguos o duplicación de llamadas | Conservar la tupla de resultado, limpiar la zona al enviar y probar cada control con mock de recuento. Sin llamadas desde eventos de navegación, gráficos ni datos. |
| Tema o CSS rompe foco, densidad o legibilidad | Preferir tema y API nativa. Si falla el CSS de una superficie, quitar esa regla y conservar el componente. Comprobar contraste real, foco, cierre y viewport en escritorio y móvil. Si el popover bloquea el acceso a 320 px o por teclado, usar un `st.expander("Gestionar datos")` común a ambas vistas con las mismas claves y controles. |
| Plotly con nombres largos o tablas anchas | Usar contenedores con anchura adaptable y ejes con espacio para etiquetas. Probar textos largos y que solo la tabla o el SQL desplazan horizontalmente. No reducir filas ni alterar valores para que quepan. |
| El visor pierde precisión o induce conclusiones indebidas | Reusar formato e inspección original. Contrastar figuras y 14 KPI con fixtures y demo. Conservar explicaciones controladas y pruebas de denominador cero. |
| Carga de vistas o apertura de detalles costosa | Mantener un solo cuerpo visible. Medir reruns con demo y un CSV cercano al límite. Si el coste de detalles plegados es relevante, evaluar renderizado bajo demanda en F4.5B con cobertura de estado, sin hacer condicional el cargador. |
| Exposición de datos al aplicar estilos o navegación | Mantener texto de usuario y fuente como texto plano, sin CSS interpolado, URL compartida, servicios de interfaz ni nuevas transferencias. El botón conserva el pipeline F2A/F2B. |

## 11. Plan para F4.5B

1. **Fijar la referencia funcional.** Guardar resultados de los tests y contrastar los 14 KPI y las dos series de la demo. Registrar la vista actual a tamaños de escritorio y móvil para comparar la jerarquía.
2. **Establecer el tema y la estructura común.** Aplicar tokens en `.streamlit/config.toml`, añadir navegación lateral y montar la cabecera y el cargador común. Validar todas las transiciones de fuente y la ausencia de llamadas al alternar vistas.
3. **Componer el Resumen.** Crear fila prioritaria, bloques secundarios, definiciones y gráficos Plotly con los mismos datos. Ajustar la orientación de canal y comprobar números, etiquetas y orden.
4. **Componer Consultas con IA.** Incorporar compositor, estado de espera, resultado, tabla, gráfico y SQL. Probar persistencia, errores, ausencia de clave y ejecución única con mocks. Mantener el almacenamiento de una sola consulta.
5. **Estabilizar y verificar.** Actualizar pruebas estructurales con los mismos resultados esperados. Revisar el navegador a los anchos y ampliaciones definidos. Ejecutar Ruff, Pytest con `-W error` y el benchmark F4 offline. Revisar el diff para comprobar el alcance antes de cerrar.

## 12. Criterios de aceptación

| Área | Comprobación para aceptar F4.5B |
|---|---|
| Jerarquía y datos | Primera fila Inversión, Ingresos, ROAS y CTR. 14 KPI con los mismos valores de la referencia. Los dos gráficos agregan exactamente la misma inversión temporal y por canal. Origen, periodo y recuentos visibles en ambas secciones con datos válidos. |
| Carga y cambio de fuente | Inicio limpio, demo de 840 registros, carga UTF-8 válida y validación del límite de 10 MiB. Cambiar o reemplazar un archivo con igual nombre invalida el resultado. Un CSV inválido muestra el motivo y permite recuperarse con el gestor. |
| Consulta | Los tres ejemplos precargan la pregunta. El campo admite 500 caracteres. Una consulta válida se envía solo al pulsar el botón y el mock lo registra una vez. Reruns, navegación y toggle no envían nada. El dashboard funciona sin clave y ante un fallo simulado del proveedor. |
| Resultado | El texto y los datos coinciden con la pregunta ejecutada y la fuente actual. Probar éxito escalar, tabla con gráfico, vacío, fuera de alcance y fallo controlado. Los valores originales, SQL plegado cuando existe y precisión de los enteros grandes se conservan. |
| Accesibilidad y responsive | Verificar teclado, foco, nombres accesibles, contraste y reflujo según §8. A 320 px se puede cargar datos, cambiar de vista, escribir y consultar resultados sin desplazamiento horizontal de la página. Los datos largos se leen mediante la región de detalle correspondiente. |
| Alcance y regresión | Suite completa con advertencias como errores, lint y benchmark offline correctos. Las preguntas, el prompt, cálculos, política SQL, oráculo, comparador y evidencias F4 se mantienen. La verificación usa mocks. |

**Validación de F4.5A.** Se ejecutó `python -m pytest -q -W error -p no:cacheprovider tests/test_app.py tests/test_f3_app.py tests/test_charts.py tests/test_presentation.py` con un `--basetemp` dedicado. Pasaron 49 pruebas en 5,26 s. La revisión de los componentes en esta fase se realizó con AppTest.

## Cierre de F4.5B

La lógica de sesión y la llamada a `analyze_question()` están en [app.py](../app.py). La composición del dashboard y el informe está en [workspace.py](../src/campaignlens/workspace.py). El [tema](../.streamlit/config.toml) mantiene el límite de carga y reduce los controles de desarrollo visibles. La [hoja estática](../.streamlit/workspace.css) aplica superficies, ritmo, acentos y marca únicamente dentro de contenedores con claves propias. Los textos pequeños sobre blanco usan el color explícito `#526177`, con contraste de 6,30:1, porque el `st.caption` nativo reducía su opacidad a 0,6.

| Comprobación reproducible | Resultado |
|---|---|
| Ruff | Sin incidencias |
| Pytest con `-W error`, Python 3.12.10 | 257 superados en 18,71 s. Cobertura combinada del 92,96 %. Cobertura de sentencias del 95,10 % y de ramas del 87,02 %. |
| Pytest con `-W error`, Python 3.13.14 | 257 superados en 11,90 s |
| Benchmark F4 offline | 20/20 con el proveedor simulado. 16 consultas correctas y cuatro rechazos fuera de alcance. |
| Fidelidad de la demo | Coincidencia exacta de los 14 KPI frente al commit inicial y de los importes de las 105 fechas y cuatro canales frente a las agregaciones de Pandas. AppTest comprueba además los 14 valores mostrados. |

### Revisión visual y autocrítica

- **Identidad y jerarquía.** La marca de tres barras, el lateral navy y los acentos índigo y teal forman un sistema reconocible. En escritorio se leen las cuatro cifras principales y los dos gráficos antes del desglose. A 768 px se agrupó la fila en dos pares tras observar que cuatro tarjetas recortaban los importes.
- **Gráficos y tablas.** Plotly usa el mismo lenguaje de color que las tarjetas. La inversión por canal conserva las cifras con barras horizontales. La tabla de IA va antes que su gráfico. El control de valores originales pasó a la izquierda para mantenerlo fuera de la zona de la barra de herramientas de la tabla.
- **Experiencia de IA.** El compositor guarda la pregunta como borrador y la respuesta tiene su propia tarjeta con la pregunta ejecutada y la fuente. Las etiquetas cortas de los ejemplos evitan el truncamiento a 320 px. Se observaron estados sin datos, consultas correctas, error simulado, resultado vacío, fuera de alcance y falta de clave.
- **Datos distintos a la demo.** Las pruebas cargan CSV sintéticos alternativos, incluido un reemplazo con el mismo nombre. En Chrome a 320 px se abrió el lateral con espacio, se cambió de sección con las flechas y se abrió el gestor con espacio. Se cargaron dos registros sintéticos y se observó la nueva inversión de 250 € en Resumen.
- **Límites.** Los controles nativos, especialmente la barra lateral plegada y la cuadrícula de datos, conservan parte de su apariencia y comportamiento de Streamlit. Se verificaron los anchos CSS de 1.440, 1.024, 768, 390 y 320 px en Chrome. Quedan pendientes lectores de pantalla, Safari, dispositivos físicos y la comprobación independiente de ampliación de texto al 200 %.

La revisión de IA se repitió en un servidor aislado con un mock por ejecución y el destino del SDK limitado a localhost. En una pasada previa, una recarga automática del arnés perdió su mock y se rechazó una petición de autenticación con una credencial ficticia. La pasada de cierre utilizó datos sintéticos y respuestas simuladas.

## Refinamiento F4.5B.2

Se revisaron las 24 capturas de F4.5B. En las imágenes de 768 y 1.024 px el lateral ocupaba 300 px y reducía el ancho de los gráficos. A 320 px la marca quedaba detrás del control de apertura. En el Resumen de escritorio, las cuatro tarjetas principales tenían el mismo peso. El informe de IA presentaba el hallazgo en una frase del mismo tamaño que el resto del contenido. La bienvenida mostraba un bloque breve dentro de un área vacía.

| Área | Decisión aplicada |
|---|---|
| Navegación | La barra superior navy mantiene visible la marca y contiene un selector nativo con estado seleccionado de alto contraste. Conserva la clave de vista y no ocupa una columna. Se adapta a dos líneas en móvil. [Control segmentado de Streamlit](https://docs.streamlit.io/develop/api-reference/widgets/st.segmented_control) |
| Resumen | El título identifica el trabajo de campaña. El origen, periodo y dimensiones forman una banda compacta. El bloque financiero navy da prioridad tipográfica a inversión e ingresos. ROAS y CTR tienen superficies independientes y la composición apila los importes a 320 px. Los otros diez indicadores conservan sus grupos. |
| Gráficos | La tarjeta de la serie diaria recibe más anchura. El eje cuantitativo usa separadores españoles, la rejilla es discreta y el importe exacto aparece en el tooltip. La línea diaria pasa por los mismos 105 días, con segmentos lineales. La agregación por canal conserva los cuatro valores. [Formato de ejes en Plotly](https://plotly.com/python/tick-formatting/) |
| Inicio | Se conserva la selección explícita del dataset. La bienvenida indica qué ofrece cada área, con un botón destacado para explorar datos sintéticos y acceso al CSV desde la cabecera. |
| IA | El editor y la acción forman una columna con los ejemplos al lado en escritorio. La conclusión usa una banda teal para los escalares y rankings ya reconocidos por la explicación determinista. Una respuesta multirregistro conserva el orden, la tabla completa, el gráfico aplicable, los valores originales y el SQL plegado. La prueba mensual de 11 filas cabe completa en la tabla. |

El CSS se ancla a contenedores con claves propias y al estado accesible `aria-checked`. La composición de dos columnas del editor usa `:has()` cuando está disponible y conserva el flujo vertical como alternativa. El navegador permitió detectar y corregir el contraste del segmento activo y la separación del símbolo de euro a 320 px.

**Comprobaciones.** Ruff pasó. Pytest con `-W error` superó 258 pruebas en Python 3.12.10 y en 3.13.14. Cobertura combinada del 92,99 % en Python 3.12. El benchmark offline obtuvo 20/20. Los 14 KPI coincidieron exactamente con la referencia y ambas figuras conservaron los valores de sus agregaciones. El arnés de revisión aplicó el mock en cada rerun, eliminó la clave y bloqueó la resolución de nombres y la conexión a direcciones externas en el proceso de verificación.

**Autocrítica.** La diferencia más visible procede de concentrar el contraste en el bloque financiero y en el hallazgo de IA, y de dar distinta anchura a las dos visualizaciones. El selector, el visor de datos y el desplegable SQL siguen siendo nativos para conservar las interacciones y el acceso a la evidencia. La revisión de navegador se limita a Chrome. Siguen pendientes otros motores, un lector de pantalla y dispositivos físicos.

## Acabado F4.5B.3

| Área | Diferencia frente a F4.5B.2 |
|---|---|
| Gráficos | Las barras de canal de la demo muestran los euros junto al dato y conservan el tooltip exacto. Los ejes comparten tipografía, rejilla y formato español. La unidad se lee en el encabezado. Los paneles se apilan hasta 800 px para mantener el ancho de las series en tablet y móvil. |
| Inversión temporal | «Diario» conserva las 105 fechas y los segmentos lineales. «Mensual» agrupa solo los meses con registros, mantiene la selección al volver de IA y señala con rayado y texto los meses cortados por el inicio o fin del CSV. El tooltip indica cuántas fechas tienen registros. No se imputan los días ni los meses ausentes. |
| Indicadores | Inversión e ingresos alinean su base tipográfica dentro del bloque navy. ROAS y CTR conservan sus superficies. Los diez indicadores secundarios se leen en dos listas con valores tabulares alineados a la derecha y separadores discretos. |
| Consultas con IA | El informe da más peso a la pregunta ejecutada y separa el hallazgo de la evidencia. Si la proyección ya está reconocida, la tabla muestra nombres como «Campaña», «Mes» e «Inversión total (€)». Los alias ambiguos o en conflicto se conservan. «Ver valores originales» recupera los alias SQL y las cifras originales. |

**Equivalencia numérica.** Los 14 KPI coinciden exactamente con la referencia. Las 105 fechas y los cuatro canales mantienen sus importes. La serie mensual concuerda con una agrupación independiente y suma 194.493,48 € en los 11 meses de la demo. Noviembre suma 6.791,21 €, tiene tres fechas con registros y se marca como parcial porque el CSV termina el 09/11/2026.

**Verificación.** Ruff pasó. Pytest con `-W error` superó 262 pruebas en Python 3.12.10 (21,21 s) y 3.13.14 (13,41 s). En Python 3.12 la cobertura combinada fue del 92,87 %, con 95,18 % de sentencias y 86,36 % de ramas. El benchmark offline obtuvo 20/20 con respuestas simuladas. El servidor de revisión aplicó el mock en cada rerun y bloqueó conexiones externas. En Chrome se comprobaron Resumen e IA a 1.440, 1.024, 768, 390 y 320 px, sin desbordamiento horizontal de la página. A 320 px se verificó con teclado el cambio de vista y la apertura del gestor de datos.

**Autocrítica.** Las etiquetas directas y las listas alineadas reducen el trabajo para encontrar una cifra. La tabla y el desplegable SQL conservan la interacción nativa de Streamlit. Las tablas anchas siguen necesitando desplazamiento interno en móvil. Otro pase general de estilo aportaría poco frente a verificar lectores de pantalla, otros navegadores y dispositivos físicos.

## Cierre de F4.5

### Nota contextual de mes parcial en consultas con IA

El informe muestra una nota junto al gráfico cuando la consulta produce una serie temporal identificada como mensual por su expresión SQL, el último mes devuelto coincide con el de la fecha máxima del CSV activo y esa fecha es anterior al último día natural del mes. En la consulta de evolución mensual de la demo, el texto es «11/2026 es un mes parcial. El CSV llega hasta el 09/11/2026». La nota describe la cobertura del CSV. Los periodos sin registros siguen ausentes y la serie conserva los valores devueltos por SQL.

Las [pruebas de interfaz con el proveedor simulado](../tests/test_f3_app.py) comprueban que la nota de noviembre aparece junto con el gráfico y la tabla de 11 filas, y que se omite en dos casos: cuando la consulta excluye el último mes del CSV y cuando el CSV llega al último día del mes devuelto.

### Validación definitiva

| Entorno | Comprobación | Resultado |
|---|---|---|
| Local, Python 3.12.10 | `python -m pytest -q -W error` | 264 pruebas superadas en 12,30 s |
| Local | Ruff | Sin incidencias |
| Local | Benchmark F4 offline | 20/20 casos con respuestas simuladas |
| GitHub Actions | Python 3.12 y Python 3.13 | Ambos trabajos superados. [Ejecución de CI de la PR #2](https://github.com/JaviHdezOlba/campaignlens-ai/actions/runs/48908124024) |
