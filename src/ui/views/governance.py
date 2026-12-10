from pathlib import Path
import streamlit as st
from src.config import settings
from src.ui.components import page_header


def render():
    page_header("AI Governance", "Understand the safeguards, accountability and limitations of ClearDesk AI.", "Workspace / AI Governance")
    st.warning("Independent portfolio prototype. Synthetic data only. Not approved for production banking use.")
    st.caption(f"Configured AI model: {settings.gemini_model} | Application version: {settings.app_version}")
    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.subheader("Human-controlled decisions")
            st.write("AI recommends; a simulated human reviewer records decisions. Case closure does not execute external actions.")
    with right:
        with st.container(border=True):
            st.subheader("Policy-grounded assistance")
            st.write("Validated policy records and structured outputs support review. AI findings are not guaranteed correct.")
    path = Path(__file__).resolve().parents[3] / "docs" / "responsible_ai.md"
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        st.error("Responsible AI documentation could not be loaded.")
        return
    st.markdown(content)
    st.download_button("Download responsible AI documentation", content, file_name="responsible_ai.md", mime="text/markdown")
