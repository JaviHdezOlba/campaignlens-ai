"""CampaignLens workspace and session flow for guarded analysis."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd
import streamlit as st

from campaignlens.analysis import analyze_question
from campaignlens.data_loader import DatasetValidationError, get_data_quality_warnings, load_campaign_csv
from campaignlens.llm_client import EXAMPLE_QUESTIONS, MAX_QUESTION_LENGTH, has_api_key
from campaignlens.workspace import (
    OVERVIEW,
    navigation,
    show_dashboard,
    show_dataset,
    show_note,
    show_page_title,
    show_report,
)

if TYPE_CHECKING:
    from streamlit.runtime.uploaded_file_manager import UploadedFile

ROOT = Path(__file__).parent
DATASET = ROOT / "data" / "demo_campaigns.csv"
EXAMPLE_LABELS = {
    "¿Qué campaña tiene mayor inversión?": "Mayor inversión por campaña",
    "¿Qué canal tiene mejor CTR?": "Mejor CTR por canal",
    "¿Cuánto se invirtió en enero de 2026?": "Inversión de enero de 2026",
}


def select_demo() -> None:
    st.session_state["demo_selected"] = True
    st.session_state["dataset_source"] = "demo"


def select_upload() -> None:
    if st.session_state.get("campaign_csv") is not None:
        st.session_state["dataset_source"] = "upload"


def use_example() -> None:
    example = st.session_state["analysis_example"]
    if example is not None:
        st.session_state["analysis_question"] = example


def clear_result() -> None:
    st.session_state.pop("last_analysis", None)
    st.session_state.pop("show_original", None)


def dataset_controls() -> UploadedFile | None:
    with st.popover("Gestionar datos", key="dataset_controls", icon=":material/dataset:", wrap=True):
        uploaded = st.file_uploader(
            "CSV de campañas (UTF-8, hasta 10 MiB)", type=["csv"],
            key="campaign_csv", on_change=select_upload,
        )
        show_note("El servidor de la app recibe y procesa el CSV. Utiliza datos sintéticos.")
        with st.container(horizontal=True, gap="xsmall"):
            st.button("Usar datos de demostración", key="use_demo", on_click=select_demo, wrap=True)
            if uploaded is not None and st.session_state.get("dataset_source") == "demo":
                st.button("Usar CSV cargado", key="use_upload", on_click=select_upload, wrap=True)
    return uploaded


def show_start() -> None:
    with st.container(key="workspace_start"):
        with st.container(key="welcome_intro", gap="small"):
            st.html(
                '<h2>De la inversión<br class="welcome-break"> al resultado.</h2>'
                '<p class="workspace-note">Analiza el rendimiento de tus campañas a partir de un CSV.'
                ' Puedes empezar con datos sintéticos.</p>'
            )
            st.button(
                "Explorar la demostración", key="start_demo", type="primary",
                on_click=select_demo, icon=":material/play_arrow:", wrap=True,
            )
        st.html(
            '<dl class="welcome-paths">'
            '<div><dt>Resumen</dt><dd>Inversión, impresiones y conversiones en 14 indicadores.</dd></div>'
            '<div><dt>Consultas con IA</dt><dd>Pregunta sobre tus campañas y revisa los datos y el SQL.</dd></div>'
            '</dl>'
        )


def show_queries(data: pd.DataFrame, dataset_id: tuple[str, bytes], source: str, period: str) -> None:
    api_configured = has_api_key()
    with st.container(key="query_composer"):
        with st.container(key="query_intro", gap="xsmall"):
            st.header("Formula una consulta")
            show_note("Compara campañas, acota un periodo o pregunta por una métrica.")
            if not api_configured:
                st.info("Las consultas con IA requieren configurar OPENAI_API_KEY en el servidor.")
        with st.container(key="query_examples"):
            st.pills(
                "Preguntas de ejemplo", EXAMPLE_QUESTIONS, key="analysis_example",
                format_func=lambda example: EXAMPLE_LABELS.get(example, example),
                on_change=use_example, disabled=not api_configured, wrap=True, persist_state="session",
            )
        with st.container(key="query_editor"):
            question = (st.text_area(
                "Pregunta sobre las campañas", key="analysis_question", height=104,
                max_chars=MAX_QUESTION_LENGTH, disabled=not api_configured, persist_state="session",
            ) or "").strip()
        with st.container(key="query_submit", horizontal=True, horizontal_alignment="distribute",
                          vertical_alignment="center", gap="small"):
            st.html(
                '<p class="workspace-note query-privacy">El servidor de la app procesa el CSV.'
                ' OpenAI recibe tu pregunta y las instrucciones de análisis, sin filas del CSV ni resultados.'
                ' Evita incluir datos sensibles.</p>',
                width="content",
            )
            submitted = st.button(
                "Ejecutar consulta", key="run_analysis", disabled=not api_configured,
                type="primary", icon=":material/play_arrow:", wrap=True,
            )
        if submitted and not question:
            st.warning("Escribe una pregunta antes de ejecutar la consulta.")

    report = st.empty()
    if submitted and question and api_configured:
        st.session_state["show_original"] = False
        with report.container(), st.spinner("Generando SQL y consultando el conjunto activo…", show_time=True):
            result = analyze_question(question, data)
        st.session_state["last_analysis"] = (dataset_id, question, result)

    saved = st.session_state.get("last_analysis")
    if saved and saved[:2] == (dataset_id, question):
        with report.container():
            show_report(saved[2], question, source, period, dataset_end=data["date"].max().date())


def main() -> None:
    st.set_page_config(
        page_title="CampaignLens AI", page_icon=":material/monitoring:",
        layout="wide",
    )
    st.html(ROOT / ".streamlit" / "workspace.css")
    with st.container(width=1360, key="workspace"):
        section = navigation()
        with st.container(key="workspace_header", horizontal=True,
                          horizontal_alignment="distribute", vertical_alignment="center"):
            show_page_title(section)
            uploaded = dataset_controls()

        active_upload = uploaded if st.session_state.get("dataset_source") != "demo" else None
        use_demo = active_upload is None and st.session_state.get("demo_selected", False)
        if active_upload is None and not use_demo:
            clear_result()
            show_start()
            return

        try:
            payload = active_upload.getvalue() if active_upload is not None else DATASET.read_bytes()
            dataset_id = ("demo" if use_demo else "upload", sha256(payload).digest())
            if st.session_state.get("dataset_id") != dataset_id:
                clear_result()
                st.session_state["dataset_id"] = dataset_id
            data = load_campaign_csv(payload)
        except (DatasetValidationError, OSError) as exc:
            clear_result()
            st.error(f"Error de validación: {exc}", title="No se pudo cargar el CSV")
            return

        source = active_upload.name if active_upload is not None else "Demostración"
        period = show_dataset(data, source, synthetic=use_demo)
        for note in get_data_quality_warnings(data):
            st.warning(note)
        if section == OVERVIEW:
            show_dashboard(data)
        else:
            show_queries(data, dataset_id, source, period)


main()
