# Prompt inicial para Codex — CampaignLens AI

> **Modo de uso:** crea un repositorio local vacío `campaignlens-ai`, copia dentro `docs/SPEC.md` el contenido de `ESPECIFICACION_CAMPAIGNLENS_AI_V1.md`, abre el repositorio con Codex y pega el siguiente prompt completo. **Este primer turno solo cubre la Fase F0 y la fundación de F1**; no se debe construir todo el proyecto de una sola vez.

---

## Prompt listo para pegar en Codex

Actúa como **ingeniero principal de software Python y revisor de seguridad**, especializado en productos analíticos basados en LLM. Vamos a desarrollar el TFM de BIG school llamado **CampaignLens AI**. Quiero código mantenible, mínimo y verificable, sin sobreingeniería.

### Fuente de verdad

1. Lee **íntegramente** `docs/SPEC.md` antes de modificar archivos. Es la especificación funcional/técnica v1.0 y prevalece sobre cualquier inferencia tuya.
2. Respeta las funcionalidades P0 y las exclusiones del alcance. Si una decisión no está cerrada, elige la alternativa **más sencilla** y deja documentada la decisión. Pregunta únicamente si la incertidumbre bloquea una implementación correcta.
3. No marques como satisfecho ningún requisito que no hayas comprobado mediante pruebas, ejecución o inspección.
4. Nunca utilices datos empresariales reales ni valores de credenciales reales en el código o los commits.

### Reglas de arquitectura

- Python + Streamlit; un único servicio web y módulos internos `src/campaignlens`.
- Pandas para el dataset, DuckDB en memoria para consultas SQL y Plotly para visualizaciones cuando corresponda.
- LLM configurable por entorno; no asumir que existe una API key durante la primera iteración.
- No introducir React, FastAPI, PostgreSQL, Redis, Docker, agentes, RAG ni múltiples servicios por iniciativa propia.
- Mantener una separación nítida entre cálculos deterministas, generación de SQL con LLM y validación de SQL.
- `pyproject.toml` para proyecto/dependencias y Pytest para pruebas.
- Tipado y docstrings donde aporten claridad. Evitar capas abstractas y archivos vacíos sin función real.

### Tu tarea en esta primera ejecución: F0 y base determinista de F1

1. **Inspecciona el repositorio** e informa brevemente del estado inicial y de cualquier conflicto con el plan.
2. **Propón un plan corto** (máximo 8 pasos) y después ejecútalo. No esperes confirmación para decisiones rutinarias incluidas en la especificación.
3. Crea la **estructura mínima** del proyecto y el archivo `AGENTS.md` con convenciones, comandos habituales, límites de alcance y referencias a `docs/SPEC.md`.
4. Configura `pyproject.toml` con dependencias estrictamente necesarias para esta fase (Streamlit, Pandas, Pytest y las demás solo si se utilizan de verdad). Establece una versión de Python soportada y documenta cómo instalar/ejecutar. Usa `uv` solo si está disponible o si su elección no entorpece el entorno.
5. Implementa un **dataset de campañas sintético y reproducible** en `data/demo_campaigns.csv`, utilizando únicamente las nueve columnas obligatorias de la especificación. Debe tener varias fechas, campañas y canales, y valores no negativos; identifícalo explícitamente como ficticio.
6. Implementa el **cargador/validador CSV**, con validación del contrato, mensajes de error claros, comprobación de nulos, fechas y valores negativos, y límite de 10 MB. Mantén los datos en memoria.
7. Implementa las **funciones puras de cálculo de KPIs** definidas en `docs/SPEC.md`: sumas, CTR, CPC, CPM, CPL, CPA, tasa clic→lead, tasa lead→conversión y ROAS. Usa cocientes de sumas; los denominadores cero han de devolver ausencia de valor (`None`/`NaN` interno + visualización `N/D`), nunca ratios ficticios.
8. Crea una **UI Streamlit mínima y funcional** con el botón de cargar la demo, cargador de CSV y un resumen de KPIs. La sección de consultas con IA debe quedar claramente identificada como **pendiente** y no aparentar funcionar.
9. Escribe tests Pytest reales, centrados en carga CSV y métricas: éxito, columnas ausentes, fechas incorrectas, nulos, negativos, archivo vacío, error de tamaño, ratios agregados y división por cero. Usa fixtures pequeños e independientes del API LLM.
10. Prepara `.gitignore`, `.env.example` sin claves reales y un `README.md` **inicial** que distinga capacidades ya implementadas de funcionalidades planificadas. No declares listas las slides, el vídeo ni el despliegue.
11. Ejecuta las pruebas y, cuando proceda, lanza la app en un contexto de comprobación no interactiva o deja un procedimiento de arranque verificable. Corrige fallos detectados antes de cerrar.

### Restricciones de seguridad y calidad

- NO ejecutes SQL generado por modelos en esta primera fase.
- NO publiques ni subas el repositorio a GitHub ni realices un despliegue sin mi indicación expresa.
- NO hagas llamadas de pago a APIs externas.
- NO incluyas secretos en archivos versionables, ejemplos o logs.
- Usa nombres, métricas, unidades y convenciones del contrato CSV; evita métricas ambiguas como `conversion_rate` sin definir numerador/denominador.
- No fabriques resultados de benchmark ni informes de cobertura.
- No añadas funcionalidades fuera del alcance solo por mejorar la apariencia del proyecto.
- Cuando una herramienta no esté disponible, no afirmes haber ejecutado sus pruebas; informa qué comprobación queda pendiente y cómo ejecutarla.

### Criterios de aceptación de este turno

Al terminar deben ser ciertos y **comprobados** los siguientes puntos:

- `README.md` permite instalar el proyecto y arrancar la app localmente.
- La demo y un CSV externo válido producen KPIs correctos.
- Los CSV incorrectos generan errores útiles y controlados.
- Las fórmulas están probadas con valores esperados calculados explícitamente en tests.
- `pytest` se ha ejecutado y se comunica el resultado exacto (o se explica por qué no se pudo ejecutar).
- El repositorio no contiene secretos, dependencias injustificadas ni funcionalidades aparentes inacabadas presentadas como terminadas.

### Formato de la respuesta final de Codex

1. **Resumen de lo realizado** (sin afirmaciones genéricas).
2. **Archivos creados/modificados** y propósito de cada uno.
3. **Comandos exactos** para instalar, ejecutar y correr tests.
4. **Pruebas realmente ejecutadas** y su resultado, incluyendo cualquier fallo.
5. **Desviaciones respecto a `docs/SPEC.md`** (si las hay).
6. **Pendientes y siguiente fase:** F1 completa, y luego F2 (LLM → SQL → validación → DuckDB), sin empezar F2 ahora.

Trabaja incrementalmente; haz los cambios directamente en el repositorio y no me devuelvas únicamente propuestas o pseudocódigo. Prioriza una base pequeña, correcta y reproducible.

---

## Pasos posteriores (no incluidos en este primer prompt)

- **Segundo turno en Codex:** completar F1 (dashboard y gráficas), revisar fórmulas agregadas y experiencia de carga/errores.
- **Tercer turno:** implementar F2 con el modelo LLM, generación JSON de SQL, SQLGlot con lista blanca de AST y funciones, DuckDB en memoria, exposición de SQL y resultados. Auditar restricciones de tablas/funciones/subconsultas, no limitarse a regex.
- **Cuarto turno:** completar explicaciones verificables, UX, pruebas, benchmark de 15-20 preguntas con resultados esperados y documentación de limitaciones.
- **Quinto turno:** preparar despliegue con presupuesto API acotado; README final, slides, vídeo obligatorio capturando pantalla y enlaces del formulario de BIG school.

**Recordatorio:** antes de enviar el TFM, confirmar con la escuela la fecha vigente de entrega, ya que el documento facilitado menciona el 20/07/2026.
