from html import escape
from pathlib import Path

import streamlit as st


ROOT_DIR = Path(__file__).resolve().parents[2]


def load_styles():
    css_path = ROOT_DIR / "assets" / "styles.css"

    if css_path.exists():
        css = css_path.read_text(encoding="utf-8")

        st.markdown(
            f"<style>{css}</style>",
            unsafe_allow_html=True
        )


def render_brand():
    st.markdown(
        """
        <div class="cd-brand">
            <div class="cd-brand-name">
                ClearDesk <span class="cd-brand-accent">AI</span>
            </div>
            <div class="cd-brand-subtitle">
                Operations Intelligence
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )


def page_header(title, description, section="Workspace"):
    st.markdown(
        f"""
        <div class="cd-eyebrow">
            {escape(section)}
        </div>
        <div class="cd-page-title">
            {escape(title)}
        </div>
        <div class="cd-page-description">
            {escape(description)}
        </div>
        """,
        unsafe_allow_html=True
    )


def metric_card(
    label,
    value,
    description,
    color="#142238"
):
    allowed_colors = {
        "#142238",
        "#2563EB",
        "#059669",
        "#D97706",
        "#DC2626"
    }

    if color not in allowed_colors:
        color = "#142238"

    st.markdown(
        f"""
        <div class="cd-metric">
            <div class="cd-metric-label">
                {escape(str(label))}
            </div>
            <div class="cd-metric-value"
                 style="color: {color}">
                {escape(str(value))}
            </div>
            <div class="cd-metric-description">
                {escape(str(description))}
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )


def empty_state(title, description):
    st.markdown(
        f"""
        <div class="cd-empty">
            <div class="cd-empty-title">
                {escape(title)}
            </div>
            <div class="cd-empty-description">
                {escape(description)}
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )


def render_footer():
    st.markdown(
        """
        <div class="cd-footer">
            ClearDesk AI · Enterprise Operations Intelligence
            <br>
            Independent portfolio prototype · Synthetic data only
            · Human-controlled decisions
        </div>
        """,
        unsafe_allow_html=True
    )