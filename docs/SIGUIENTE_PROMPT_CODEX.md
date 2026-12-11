# Prompt para Codex: revisión de la versión inicial F0/F1

Este prompt sustituye al prompt de **creación desde cero** cuando se abre el paquete de código ya generado. No vuelvas a generar la arquitectura completa ni a sobreescribir código comprobado sin motivo.

---

Estás trabajando en el repositorio **CampaignLens AI**, TFM del Máster en Desarrollo con IA de BIG school.

1. Lee íntegramente `AGENTS.md`, `docs/SPEC.md`, `README.md` y `docs/ESTADO_Y_SIGUIENTES_PASOS.md`.
2. Inspecciona la estructura existente. Es un prototipo **F0/F1**, no un proyecto terminado: todavía no hay integración LLM ni ejecución de SQL.
3. Sin añadir funcionalidades, prepara el entorno local y ejecuta `python -m pytest -q`. Informa del resultado exacto.
4. Comprueba el funcionamiento de la aplicación con `python -m streamlit run app.py` y el dataset sintético `data/demo_campaigns.csv`. Si no puedes interactuar con la UI, explica con precisión qué queda pendiente de verificación visual.
5. Revisa las fórmulas: CTR, CPC, CPM, CPL, CPA, ROAS y tasas de clic→lead y lead→conversión deben usar ratios de sumas y tratar los ceros como N/D.
6. Audita validaciones y problemas evidentes de código o documentación. Corrige exclusivamente los errores encontrados, ejecutando tests nuevamente.
7. Devuélveme un informe breve con estado, resultado de pruebas, archivos modificados, riesgos abiertos y propuesta de cambios mínimos para F2 (LLM → SQLGlot → DuckDB). **No implementes F2 todavía.**

Reglas: no publicar el repositorio; no desplegar ni realizar llamadas a APIs de pago; no incorporar secretos, datasets empresariales ni nuevas dependencias sin necesidad. No declarar pruebas ejecutadas si no lo están. Trabaja de forma incremental y conserva el alcance v1.
