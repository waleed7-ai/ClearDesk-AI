import streamlit as st

from src.database import db

from src.ui.components import (
    load_styles,
    render_brand,
    page_header,
    empty_state,
    render_footer
)

from src.ui.views import (
    overview,
    submit_request,
    case_management,
    review_queue,
    analytics_view,
    policy_library,
    governance
)
st.set_page_config(
    page_title="ClearDesk AI | Operations Intelligence",
    page_icon=":material/dashboard:",
    layout="wide",
    initial_sidebar_state="expanded"
)


load_styles()


try:
    db.initialize()

except Exception:
    st.error(
        "The application database could not be initialized. "
        "Please check the local configuration."
    )
    st.stop()


PAGES = {
    "Overview": ":material/dashboard:",
    "Submit Request": ":material/add_circle:",
    "Case Management": ":material/folder_open:",
    "Review Queue": ":material/fact_check:",
    "Analytics": ":material/monitoring:",
    "Policy Library": ":material/menu_book:",
    "AI Governance": ":material/shield:"
}


if "active_page" not in st.session_state:
    st.session_state.active_page = "Overview"


with st.sidebar:

    render_brand()

    st.markdown("##### WORKSPACE")

    for page, icon in PAGES.items():

        active = (
            st.session_state.active_page == page
        )

        if st.button(
            page,
            icon=icon,
            key=f"nav_{page}",
            width="stretch",
            type="primary" if active else "secondary"
        ):

            st.session_state.active_page = page
            st.rerun()

    st.divider()

    st.markdown("##### ENVIRONMENT")

    st.markdown(
        """
        <div style="color: #CBD5E1; font-size: 12px;">
            <span style="color: #34D399;">●</span>
            Local workspace
        </div>
        <div style="color: #94A3B8; font-size: 11px;
                    margin-top: 8px;">
            Synthetic data environment<br>
            Human review required
        </div>
        """,
        unsafe_allow_html=True
    )

    st.write("")

    st.caption("ClearDesk AI · v0.1.0")


selected_page = st.session_state.active_page


if selected_page == "Overview":

    overview.render()

elif selected_page == "Submit Request":

    submit_request.render()

elif selected_page == "Case Management":

    case_management.render()

elif selected_page == "Review Queue":

    review_queue.render()

elif selected_page == "Analytics":

    analytics_view.render()

elif selected_page == "Policy Library":

    policy_library.render()

elif selected_page == "AI Governance":

    governance.render()

else:

    page_header(
        selected_page,
        "Enterprise operations workspace."
    )

    empty_state(
        "Module under development",
        "This workspace will be connected "
        "to the workflow engine in the next stage."
    )


render_footer()