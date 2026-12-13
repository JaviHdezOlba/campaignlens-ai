"""CampaignLens workspace and session flow for guarded analysis."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd
import streamlit as st

from campaignlens.analysis import analyze_question
from campaignlens.comparison_view import reset_comparison, show_comparison
from campaignlens.data_loader import DatasetValidationError, get_data_quality_warnings, load_campaign_csv
from campaignlens.guided import QUESTIONS as GUIDED_QUESTIONS, run_guided
from campaignlens.llm_client import EXAMPLE_QUESTIONS, MAX_QUESTION_LENGTH, has_api_key
from campaignlens.quality_view import reset_quality, show_quality
from campaignlens.report import render_report, repetition_notice
from campaignlens.sample_preview import sample_preview
from campaignlens.workspace import (
    COMPARE,
    OVERVIEW,
    QUALITY,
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
QUALITY_EXAMPLE = ROOT / "docs" / "examples" / "quality-review.csv"
EXAMPLE_LABELS = {
    "¿Qué campaña tiene mayor inversión?": "Mayor inversión por campaña",
    "¿Qué canal tiene mejor CTR?": "Mejor CTR por canal",
    "¿Cuánto se invirtió en enero de 2026?": "Inversión de enero de 2026",
    "¿Cuál es el coste por lead de cada campaña?": "Coste por lead · Campañas",
    "¿Qué canal registra el mayor ROAS?": "Mayor ROAS por canal",
    "¿Cómo evoluciona la inversión por mes?": "Inversión por mes",
}


def select_demo(source: str = "demo") -> None:
    st.session_state["dataset_source"] = source
    _close_data_menu()


def _close_data_menu() -> None:
    if st.session_state.get("dataset_controls"):
        st.session_state["dataset_controls"] = False


def select_upload() -> None:
    if st.session_state.get("campaign_csv") is not None:
        st.session_state["dataset_source"] = "upload"
    elif st.session_state.get("dataset_source") == "upload":
        st.session_state.pop("dataset_source", None)
    _close_data_menu()


def use_example() -> None:
    example = st.session_state["analysis_example"]
    if example is not None:
        st.session_state["analysis_question"] = example


def clear_result() -> None:
    reset_comparison()
    reset_quality()
    if st.session_state.pop("dataset_id", None) is not None:
        st.session_state["dataset_revision"] = st.session_state.get("dataset_revision", 0) + 1
    st.session_state.pop("guided_result", None)
    st.session_state.pop("guided_original", None)
    st.session_state.pop("last_analysis", None)
    st.session_state.pop("analysis_question", None)
    st.session_state.pop("analysis_example", None)
    st.session_state.pop("show_original", None)


def dataset_controls() -> UploadedFile | None:
    with st.popover(
        "Gestionar datos", key="dataset_controls", icon=":material/dataset:", wrap=True, on_change="rerun",
    ):
        uploaded = st.file_uploader(
            "CSV de campañas (UTF-8, hasta 10 MiB)", type=["csv"],
            key="campaign_csv", on_change=select_upload,
        )
        show_note("El servidor de la app recibe y procesa el CSV. Utiliza datos sintéticos.")
        with st.container(horizontal=True, gap="xsmall"):
            st.button("Usar datos de demostración", key="use_demo", on_click=select_demo, wrap=True)
            st.button(
                "Probar ejemplo con avisos", key="use_review", on_click=select_demo, args=("review",), wrap=True,
                help="Carga ocho registros sintéticos para probar la vista Calidad.",
            )
            if uploaded is not None and st.session_state.get("dataset_source") in ("demo", "review"):
                st.button("Usar CSV cargado", key="use_upload", on_click=select_upload, wrap=True)
    return uploaded


def show_start(section: str) -> None:
    try:
        preview = sample_preview(load_campaign_csv(DATASET))
    except (OSError, DatasetValidationError):
        preview = ""
    with st.container(key="workspace_start"):
        with st.container(key="welcome_intro", gap="medium"):
            st.html(
                '<p class="eyebrow">Analítica de campañas</p>'
                '<h1>De la inversión<br> <span>al resultado.</span></h1>'
                '<p class="workspace-note">Descubre qué canales convierten y cuánto cuesta captar cada lead. '
                'Carga tu CSV o explora la demo con datos sintéticos.</p>'
            )
            st.button(
                {
                    OVERVIEW: "Explorar la demostración", COMPARE: "Comparar con la demo",
                    QUALITY: "Revisar la demo",
                }.get(section, "Consultar la demo"),
                key="start_demo", type="primary", on_click=select_demo,
                icon=":material/arrow_forward:", wrap=True,
            )
        if preview:
            st.html(preview)
    st.html(
        '<dl class="welcome-paths">'
        '<div><dt>Resumen</dt><dd>Inversión, impresiones y conversiones en 14 indicadores.</dd></div>'
        '<div><dt>Comparar</dt><dd>Compara campañas, canales o dos periodos consecutivos.</dd></div>'
        '<div><dt>Calidad</dt><dd>Localiza fechas sin datos y filas que conviene revisar.</dd></div>'
        '<div><dt>Consultas</dt><dd>Revisa la respuesta, los datos y el SQL paso a paso.</dd></div>'
        '</dl>'
    )


def show_guided(data: pd.DataFrame, dataset_id: tuple[str, bytes], source: str, period: str) -> None:
    with st.container(key="guided_library"):
        st.header("Consultas preparadas")
        show_note("Elige una pregunta. DuckDB ejecuta SQL predefinido sobre los datos activos, sin llamar a la IA.")
        with st.container(horizontal=True, vertical_alignment="bottom"):
            question = st.selectbox(
                "Pregunta de la biblioteca", list(GUIDED_QUESTIONS),
                key="guided_question", persist_state="session",
                format_func=lambda example: EXAMPLE_LABELS.get(example, example),
            )
            submitted = st.button(
                "Ver resultado", key="run_guided", icon=":material/play_arrow:", type="primary",
                disabled=not question,
            )
    saved = st.session_state.get("guided_result")
    if submitted and question:
        st.session_state["guided_original"] = False
        saved = (dataset_id, question, run_guided(data, question))
        st.session_state["guided_result"] = saved
    if saved and saved[:2] == (dataset_id, question):
        show_report(
            saved[2], saved[1], source, period, dataset_start=data["date"].min().date(),
            dataset_end=data["date"].max().date(), guided=True,
        )
    else:
        st.session_state.pop("guided_result", None)


def show_queries(
    data: pd.DataFrame, dataset_id: tuple[str, bytes], source: str, period: str, *, api_configured: bool,
) -> None:
    if not api_configured:
        show_guided(data, dataset_id, source, period)
    panel = st.container() if api_configured else st.expander("Consulta libre con IA · Desactivada")
    with panel, st.container(key="query_composer"):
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
            show_report(
                saved[2], question, source, period,
                dataset_start=data["date"].min().date(), dataset_end=data["date"].max().date(),
            )


def main() -> None:
    st.set_page_config(
        page_title="CampaignLens AI", page_icon=":material/monitoring:",
        layout="wide",
    )
    st.html(ROOT / ".streamlit" / "workspace.css")
    with st.container(horizontal_alignment="center"), st.container(width=1360, key="workspace"):
        with st.container(key="workspace_nav", horizontal=True, horizontal_alignment="distribute",
                          vertical_alignment="center", gap="small"):
            api_configured = has_api_key()
            section = navigation(api_configured=api_configured)
            uploaded = dataset_controls()

        choice = st.session_state.get("dataset_source")
        use_demo = choice in ("demo", "review")
        active_upload = None if use_demo else uploaded
        if active_upload is None and not use_demo:
            clear_result()
            show_start(section)
            return

        try:
            if active_upload is not None:
                payload, kind, source = active_upload.getvalue(), "upload", active_upload.name
            elif choice == "review":
                payload, kind, source = QUALITY_EXAMPLE.read_bytes(), "review", "Ejemplo con avisos"
            else:
                payload, kind, source = DATASET.read_bytes(), "demo", "Demostración"
            dataset_id = (kind, sha256(payload).digest())
            if st.session_state.get("dataset_id") != dataset_id:
                clear_result()
                st.session_state["dataset_id"] = dataset_id
            data = load_campaign_csv(payload)
        except (DatasetValidationError, OSError) as exc:
            clear_result()
            st.error(f"Error de validación: {exc}", title="No se pudo cargar el CSV")
            return

        with st.container(key="workspace_header", gap="xsmall"):
            with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
                show_page_title(section)
                export = st.container(width="content", key="report_export")
            period = show_dataset(data, source, synthetic=use_demo)
        if section == QUALITY:
            show_quality(data)
            return
        warnings = get_data_quality_warnings(data)
        for note in warnings:
            st.warning(note)
        repeats = int(data.duplicated().sum())
        if repeats:
            show_note(repetition_notice(repeats))
        if section not in (OVERVIEW, COMPARE):
            show_queries(data, dataset_id, source, period, api_configured=api_configured)
            return
        report = show_dashboard(data, period) if section == OVERVIEW else show_comparison(data)
        if report is not None:
            styles = (ROOT / ".streamlit" / "report.css").read_text(encoding="utf-8")
            document = render_report(report, kind, has_warnings=bool(warnings), styles=styles, repeats=repeats)
            export.download_button(
                "Descargar informe", data=document, mime="text/html", on_click="ignore",
                file_name=f"campaignlens-{report.file_tag}-{data['date'].max():%Y-%m-%d}.html",
                key=f"download_{sha256(document).hexdigest()[:16]}", icon=":material/download:",
                help="Informe HTML con los 14 indicadores y sus fórmulas. Ábrelo sin conexión o imprímelo como PDF.",
            )


main()
