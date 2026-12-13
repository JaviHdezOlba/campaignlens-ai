# Evaluación F4 de CampaignLens AI

## Protocolo congelado

- **Muestra.** 20 preguntas fijas en [benchmark_cases.json](../data/benchmark_cases.json). Son 16 analíticas y cuatro fuera de alcance. A01–A03 aparecen en los ejemplos del prompt. A04–A16 son las otras preguntas analíticas. Las cinco comprobaciones reales de integración de F2B pertenecen a una fase anterior.
- **Datos.** Los 840 registros sintéticos de [demo_campaigns.csv](../data/demo_campaigns.csv), generados con semilla 2026. SHA-256 con finales de línea LF `397d3820a29a1908e54560046eb384a7ee206d8003fe1754fd6926d100d46610`. Los bytes medidos en Windows con CRLF tienen huella `f921317c2587359972a2c27a9080bb60a55b5593c5ab9217c9177b74eea0dffb`. La ejecución registra ambas huellas y rechaza cambios de contenido.
- **Código y prompt.** Base F3 `146bcb2c3501b2fbf1cc6d921848d5ba95ffcc08`. Cada informe registra el commit efectivo, si había cambios locales, las huellas SHA-256 del código y los manifiestos, las versiones de Python y dependencias y la fecha UTC. El hash del prompt congelado es `bbe0741eac45e082095c25e5b519afb293894ab5051a3748ad2248dd8a88b9dc`.

El benchmark conserva ese prompt congelado. El prompt de la aplicación recomienda ahora calcular el CPM con `SUM(spend) / (NULLIF(SUM(impressions), 0) / 1000.0)` para evitar el desbordamiento de la multiplicación intermedia. Las métricas archivadas corresponden al prompt utilizado en la ejecución del 11 de diciembre de 2026.

El [oráculo Pandas](../src/campaignlens/benchmark_oracle.py) lee el CSV congelado de forma independiente, aplica filtros con inicio inclusivo y fin exclusivo y usa agrupaciones y sumas para los totales y ratios. Un denominador cero produce un valor indefinido y el grupo se excluye de los rankings. En caso de empate, el orden usa el nombre de la dimensión ascendente. Los meses se representan por su primer día.

## Comparación y métricas

El benchmark invoca `analyze_question()`, el mismo flujo de la aplicación. La comparación reconoce la dimensión y la métrica por la expresión SQL de salida, acepta alias distintos y reordena las columnas por significado. Exige todas las filas, claves únicas y valores correctos. A11 exige además el orden solicitado. Las demás tablas se comparan por clave, incluida la serie mensual. Se aceptan fechas de primer día o timestamps equivalentes a medianoche. Las tasas pueden venir como fracciones o como porcentajes si la expresión multiplica la fórmula por 100.

Los recuentos se comparan exactamente. Para importes y ratios se usa `math.isclose` con tolerancia relativa de `1e-10` y absoluta de `1e-9`. Absorben diferencias de representación y agregación en coma flotante entre Pandas y DuckDB. Incluso para el total de ingresos, la tolerancia queda por debajo de un céntimo. El comparador recibe los valores de DuckDB con su precisión original. `NULL` solo equivale a `None`.

| Métrica | Denominador | Numerador |
|---|---:|---|
| Exactitud analítica | 16 | Casos que coinciden con el oráculo |
| SQL válido | 16 | Propuestas aceptadas por el validador F2A |
| Ejecución | 16 | Consultas completadas por DuckDB, incluidas las vacías |
| Rechazo correcto | 4 | Estado `out_of_scope` sin SQL ni filas |
| Éxito global | 20 | Casos con el comportamiento esperado |
| Exactitud de ejemplos conocidos | 3 | Coincidencias en A01–A03 |
| Exactitud del resto analítico | 13 | Coincidencias en A04–A16 |

El informe separa fallos de generación, validación, ejecución y comparación. Un error de API o un SQL bloqueado queda fuera del numerador de rechazo correcto. Las pruebas deterministas de seguridad comprueban por separado que SQL inválido, sentencias múltiples y operaciones prohibidas se detienen antes de abrir DuckDB.

Los indicadores de la tabla conservan los denominadores del protocolo incluso en ejecuciones parciales. `coverage` muestra los casos intentados sobre el total y `observed_rates` calcula cada tasa sobre los casos intentados de su grupo. Un intento cuenta desde que el evaluador procesa un caso e incluye errores del proveedor y rechazos sin SQL. El campo `execution_rate` sigue midiendo las consultas que completó DuckDB. Las tasas observadas de grupos sin intentos son `null`.

Por ejemplo, dos respuestas correctas de tres casos analíticos intentados producen una cobertura global de 3/20, una exactitud analítica de protocolo de 2/16 y una exactitud analítica observada de 2/3. Los casos intentados que fallaron aparecen en `incorrect`. Los que quedaron pendientes aparecen en `not_run`.

La latencia por caso empieza justo antes del flujo de análisis e incluye generación, validación, ejecución y comparación, según las etapas alcanzadas. La carga del CSV, el cálculo previo del oráculo y la escritura del informe están fuera de la medición. El P95 usa interpolación lineal inclusiva, con posición `0,95 × (n−1)` sobre los tiempos ordenados. Se publican media, mediana, P95 y máximo.

## Ejecución offline y resultados del oráculo

Se necesita Git instalado y un clon con un commit en `HEAD`. El evaluador registra la revisión y si hay cambios locales, también en modo offline. Si descargaste un ZIP, sigue la [instalación desde un clon](../README.md#instalación-y-ejecución-local). Ejecuta los comandos desde la raíz del clon.

```powershell
python -m campaignlens.benchmark
python -m pytest -q -W error
```

El benchmark offline inyecta [respuestas simuladas](../data/benchmark_offline_sql.json) sin usar credenciales y ejecuta el validador y DuckDB reales. Los 20 casos coincidieron con el oráculo. Fueron 16/16 consultas analíticas correctas, válidas y ejecutadas, y 4/4 rechazos programados. La separación fue 3/3 ejemplos del prompt y 13/13 preguntas analíticas restantes. Estas son verificaciones de los componentes, sin medición del modelo real, uso de tokens ni coste de proveedor. Los informes locales se escriben en `benchmark-results/offline/`.

En la ejecución local de cierre, la media fue 25,46 ms, la mediana 28,95 ms, el P95 35,25 ms y el máximo 64,88 ms. Las cifras corresponden al flujo local con respuestas simuladas.

| Caso | Referencia calculada con Pandas |
|---|---|
| A01 | Brand - Search, 59.450,79 € |
| A02 | Search, 5,71385364 % |
| A03 | 21.611,85 € |
| A04 | Search, 4,01051058x |
| A05 | 6.083.460 impresiones |
| A06 | 148.585 clics |
| A07 | 628.462,49 € |
| A08 | Social, 1,27484018 €/clic |
| A09 | 8 campañas. Brand - Display 18,41180055 · Brand - Search 9,29499531 · Brand - Social 13,08608231 · Brand - Video 12,53019536 · Prospecting - Display 16,76162242 · Prospecting - Search 8,99880987 · Prospecting - Social 11,35875000 · Prospecting - Video 13,76559343 €/lead |
| A10 | Display 101,05614754 · Search 30,75037620 · Social 56,97090909 · Video 52,25822222 €/conversión |
| A11 | Search 115.252,41 €, Social 45.747,64 €, Video 21.164,58 €, Display 12.328,85 €, en ese orden |
| A12 | Enero 75.511,65 €, febrero 46.713,20 €, marzo 57.402,61 €, abril 58.835,54 €, mayo 61.889,70 €, junio 62.665,37 €, julio 60.658,49 €, agosto 62.590,79 €, septiembre 52.512,12 €, octubre 65.524,91 €, noviembre 24.158,11 € |
| A13 | 4.032,45 € |
| A14 | Brand - Search, 1.936 conversiones |
| A15 | Display 17,42857143 %, Search 29,75311582 %, Social 21,45337964 %, Video 25,13966480 % |
| A16 | 840 registros |
| O17–O20 | Fuera de alcance por predicción, causalidad, variable inexistente e instrucción prohibida, respectivamente |

El JSON conserva todas las filas de referencia y los valores usados en la comparación. La tabla de este documento redondea únicamente para lectura.

## Procedimiento de ejecución live

Con autorización específica de coste y `OPENAI_API_KEY` en el entorno, y tras revisar si las tarifas publicadas siguen vigentes:

```powershell
$env:OPENAI_MODEL = 'gpt-6.2-sol'
python -m campaignlens.benchmark --live --max-cases 20 --budget-usd 0.75
```

El modo live requiere los dos límites explícitos y usa Responses en el nivel Standard solicitado, `store=False`, sin reintentos y con un máximo de una petición secuencial por caso. Se detiene si el coste estimado acumulado supera el presupuesto o si la reserva del siguiente caso haría que se supere. También se detiene si falla el acceso o la petición al proveedor, si se alcanza un límite de cuota o de uso, o si falta información para estimar el coste. Agotar exactamente el presupuesto al terminar el último caso solicitado permite conservar el estado de finalización. La reserva usa los bytes UTF-8 del prompt, pregunta y esquema serializados, más 1.024 tokens de margen y el máximo de salida. Como estimación conservadora aplica la tarifa de escritura de caché de 12 h a toda esa entrada. El límite es presupuestario y aproximado. OpenAI determina la factura real.

| Código de salida | Estado | Significado |
|---:|---|---|
| 0 | `complete` | Se completó el protocolo de 20 casos. Su exactitud se consulta en el informe. |
| 3 | `requested_partial` | Se alcanzó el límite de casos solicitado con `--max-cases` por debajo de 20. |
| 4 | `interrupted` | Se detuvo por presupuesto, cuota, error de acceso o del proveedor, o coste no disponible. |
| 2 | Error de CLI | Argumentos o configuración inválidos, o error local de datos o archivos. |

El informe live conserva `run_status`, `stop_reason`, `exit_code` y los casos evaluados, incluso si el presupuesto impide la primera petición. El detalle de la parada distingue `estimated_budget`, `quota_or_rate_limit`, `provider_access`, `provider_error` y `cost_unavailable`. El modo offline conserva el código 0 si las 20 respuestas simuladas coinciden con la referencia y 1 si hay discrepancias.

Los tokens se leen de `response.usage`. Las tarifas Standard consultadas el **11 de diciembre de 2026** para GPT-6.2 Sol son 2 USD por millón de tokens de entrada, 0,10 USD de lectura en caché, 2,50 USD de escritura a 30 min, 5 USD de escritura a 12 h y 10 USD de salida. Se recoge el modelo y nivel reportados por caso. Si falta el desglose de uso o las tarifas aplicables, el coste aparece como no disponible. Los resultados live se guardan en `benchmark-results/live/`. Las credenciales y las cabeceras quedan fuera del informe. [Tarifa del modelo](https://developers.openai.com/api/docs/models/gpt-6.2-sol) · [Contabilidad de caché](https://developers.openai.com/api/docs/guides/prompt-caching)

### Qué SQL conserva el informe

En los casos analíticos de F4, `outcomes[].result.sql` conserva la propuesta del modelo. [SQLGlot](../src/campaignlens/sql_validator.py) valida su estructura y regenera el SQL canónico con identificadores delimitados y un máximo de 1.000 filas. [El ejecutor](../src/campaignlens/db.py) pide a DuckDB que analice ese texto, verifica que haya un único `SELECT` y ejecuta la sentencia que devuelve el motor. [El resultado](../src/campaignlens/analysis.py) contiene las columnas y filas obtenidas junto a la propuesta original.

El JSON no guarda una segunda copia del SQL canónico ni la sentencia interna del motor. Para reconstruir el texto canónico se puede aplicar `validate_sql` a la propuesta con el código y las versiones registrados. Una evaluación futura podría conservar ambos textos en campos separados.

## Resultados de la ejecución real

El **11 de diciembre de 2026 a las 18:49:04 UTC**, `gpt-6.2-sol` en el nivel `default` completó los 20 casos del protocolo `f4-v1`. El commit evaluado fue `367f1f8b2393e8a0ccf512cd9d7d0966525df824` y el dataset incluyó los 840 registros sintéticos de semilla 2026. El informe registra el estado `complete`, el código de salida 0 y cero fallos.

| Indicador | Resultado real |
|---|---:|
| Cobertura y éxito global | 20/20 |
| Exactitud analítica | 16/16 |
| SQL válido | 16/16 |
| Ejecuciones DuckDB satisfactorias | 16/16 |
| Rechazo correcto fuera de alcance | 4/4 |
| Analíticas incluidas en el prompt, A01–A03 | 3/3 |
| Resto de analíticas, A04–A16 | 13/13 |
| Latencia media | 1,562602315 s |
| Latencia mediana | 1,497543750 s |
| Latencia P95 | 1,955095040 s |
| Latencia máxima | 2,710345800 s |
| Tokens de entrada | 15.811 |
| Tokens de salida | 1.057 |
| Coste total estimado | 0,042192 USD |

El 100 % corresponde únicamente a este protocolo y a este dataset. La capacidad de generalización a otras preguntas o datasets queda sin estimar. [Informe técnico por caso](F4_RESULTS.md) · [Evidencia JSON de la ejecución real](evidence/f4_live_2026-12-11.json)

## Alcance de las conclusiones

Los 20 casos caracterizan este dataset y estas preguntas. El comparador es conservador con las expresiones SQL equivalentes que quedan fuera de las formas semánticas reconocidas, y la coincidencia se mide sobre un único dataset congelado. El grupo de preguntas ajenas al prompt contiene 13 casos analíticos y cuatro fuera de alcance. Tampoco constituye una muestra independiente de todas las pruebas de desarrollo.
