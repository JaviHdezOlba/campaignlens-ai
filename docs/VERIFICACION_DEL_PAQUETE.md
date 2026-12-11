# Informe de verificación del paquete inicial

Fecha de preparación: 2026-12-10.

- Se generó `data/demo_campaigns.csv` mediante `scripts_generate_demo.py`: 840 observaciones sintéticas reproducibles, 8 campañas, 4 canales.
- Se comprobaron los módulos `data_loader`, `metrics` y `charts` mediante `pytest` en el entorno de creación: **29 tests superados** (Python 3.13.5, Pandas 2.2.3, Plotly 6.5.2, Pytest 9.0.2).
- **La UI Streamlit aún no se ha probado en navegador** porque Streamlit no está instalado en ese entorno. No se afirma que el deploy esté operativo.
- No existe integración con un LLM, generación/validación SQL ni conexión DuckDB en este entregable.
- No hay repositorio público, URL de demo, slides ni vídeo aún. No hay login ni credenciales.

Para reproducir el resultado: instalar dependencias según README, ejecutar `python -m pytest -q` y abrir la app con `python -m streamlit run app.py`.
