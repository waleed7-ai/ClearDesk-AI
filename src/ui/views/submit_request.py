import logging

import streamlit as st
from pydantic import ValidationError

from src.models import RequestInput
from src.document_processor import document_processor
from src.workflow_engine import (
    workflow_engine,
    WorkflowProcessingError
)
from src.database import WorkflowStateError

from src.ui.components import page_header


logger = logging.getLogger(__name__)


DEPARTMENTS = [
    "Information Technology",
    "Finance",
    "Human Resources",
    "Risk and Compliance",
    "Operations",
    "Customer Service",
    "Administration",
    "Other"
]


def extract_document(uploaded_file):

    try:
        result = document_processor.process(
            uploaded_file.name,
            uploaded_file.getvalue()
        )

        return result

    except Exception as error:

        logger.warning(
            "Document processing failed: %s",
            type(error).__name__
        )

        st.error(
            "The document could not be processed. "
            "Please check its format, size and contents."
        )

        return None


def render_submission_result():

    result = st.session_state.get(
        "last_submission"
    )

    if not result:
        return

    with st.container(border=True):

        st.subheader("Submission result")

        if result["analysis_completed"]:

            st.success(
                "Request submitted and AI analysis completed."
            )

        elif result["processing_failed"]:

            st.warning(
                "Your request has been saved, but AI analysis "
                "could not be completed. Do not submit it again. "
                "The existing case can be retried."
            )

        else:

            st.success(
                "Your request has been saved successfully."
            )

        col1, col2 = st.columns(2)

        with col1:
            st.metric(
                "Case reference",
                result["reference"]
            )

        with col2:
            st.metric(
                "Workflow status",
                result["status"]
            )

        left, right = st.columns(2)

        with left:

            if st.button(
                "View case management",
                icon=":material/folder_open:",
                width="stretch",
                key="submission_view_case"
            ):

                st.session_state.active_page = (
                    "Case Management"
                )

                st.rerun()

        with right:

            if st.button(
                "Create another request",
                icon=":material/add_circle:",
                width="stretch",
                key="submission_create_another"
            ):

                st.session_state.pop(
                    "last_submission",
                    None
                )

                st.session_state.submission_form_version += 1

                st.rerun()


def render():

    page_header(
        "Create a new request",
        (
            "Submit an operational request for AI-assisted "
            "assessment, policy guidance and human review."
        ),
        "Workspace / Submit Request"
    )

    if "submission_form_version" not in st.session_state:
        st.session_state.submission_form_version = 0

    version = st.session_state.submission_form_version

    if st.session_state.get("last_submission"):

        render_submission_result()
        return

    st.info(
        "Synthetic data environment. Do not enter real "
        "customer records, passwords, confidential banking "
        "information or personal identifiers."
    )

    main, side = st.columns([2.2, 1])

    with main:

        with st.container(border=True):

            st.subheader("01 · Request details")

            st.caption(
                "Provide the basic information needed "
                "to register your request."
            )

            col1, col2 = st.columns(2)

            with col1:

                employee_name = st.text_input(
                    "Employee name *",
                    placeholder="e.g. Alex Morgan",
                    max_chars=100,
                    key=f"employee_{version}"
                )

            with col2:

                department = st.selectbox(
                    "Department *",
                    options=DEPARTMENTS,
                    index=None,
                    placeholder="Select department",
                    key=f"department_{version}"
                )

            subject = st.text_input(
                "Request subject *",
                placeholder=(
                    "e.g. Financial reporting system access"
                ),
                max_chars=200,
                key=f"subject_{version}"
            )

        with st.container(border=True):

            st.subheader("02 · Supporting information")

            input_method = st.radio(
                "Input method",
                [
                    "Manual entry",
                    "Upload document"
                ],
                horizontal=True,
                key=f"input_method_{version}"
            )

            document_name = None
            document_text = ""
            document_valid = True

            if input_method == "Upload document":

                uploaded_file = st.file_uploader(
                    "Upload request document",
                    type=["pdf", "txt"],
                    accept_multiple_files=False,
                    key=f"document_{version}"
                )

                st.caption(
                    "Supported formats: PDF and TXT. "
                    "Maximum upload size: 10 MB. "
                    "Scanned PDFs without extractable "
                    "text are not supported."
                )

                if uploaded_file is None:

                    document_valid = False

                else:

                    document_result = extract_document(
                        uploaded_file
                    )

                    if document_result is None:

                        document_valid = False

                    else:

                        document_name = (
                            document_result.filename
                        )

                        document_text = (
                            document_result.text
                        )

                        st.success(
                            "Document text extracted successfully."
                        )

                        col1, col2 = st.columns(2)

                        with col1:

                            st.metric(
                                "Characters extracted",
                                document_result.character_count
                            )

                        with col2:

                            st.metric(
                                "Pages",
                                document_result.page_count
                                if document_result.page_count
                                is not None
                                else "N/A"
                            )

                        if document_result.truncated:

                            st.warning(
                                "The document exceeded the "
                                "supported text limit. Only "
                                "the extracted portion will "
                                "be included in the analysis."
                            )

                        with st.expander(
                            "Preview extracted document text"
                        ):

                            st.text(document_text)

                description = st.text_area(
                    "Additional context (optional)",
                    placeholder=(
                        "Provide any information that "
                        "is not included in the document."
                    ),
                    height=140,
                    max_chars=5000,
                    key=f"context_{version}"
                )

            else:

                description = st.text_area(
                    "Request description *",
                    placeholder=(
                        "Describe your request, business "
                        "justification and supporting details."
                    ),
                    height=220,
                    max_chars=30000,
                    key=f"description_{version}"
                )

        with st.container(border=True):

            st.subheader("03 · Processing preferences")

            run_analysis = st.checkbox(
                "Run AI analysis immediately after submission",
                value=True,
                key=f"run_analysis_{version}"
            )

            st.caption(
                "AI analysis may take several minutes, "
                "depending on API availability."
            )

            confirmed = st.checkbox(
                "I confirm that this request contains only "
                "synthetic or fictional information.",
                key=f"confirmation_{version}"
            )

            submit = st.button(
                (
                    "Submit & Run AI Analysis"
                    if run_analysis
                    else "Submit Request"
                ),
                icon=":material/send:",
                type="primary",
                width="stretch",
                disabled=not confirmed,
                key=f"submit_{version}"
            )

    with side:

        with st.container(border=True):

            st.subheader("Processing workflow")

            st.markdown(
                """
                **1. Register request**

                Create a unique case reference and
                preserve the original submission.

                **2. Classify and assess**

                Identify the request category and
                relevant fictional enterprise policies.

                **3. Generate recommendations**

                Assess priority, missing information,
                risk indicators and suggested actions.

                **4. Human review**

                An authorized reviewer must assess
                the AI recommendations.
                """
            )

        with st.container(border=True):

            st.subheader("Supported requests")

            st.markdown(
                """
                - IT Support
                - Access Management
                - Finance
                - Human Resources
                - Compliance
                - Operations
                - General requests
                """
            )

        with st.container(border=True):

            st.subheader("Responsible AI")

            st.caption(
                "ClearDesk AI provides decision support. "
                "It does not independently grant access, "
                "approve payments, investigate incidents "
                "or execute external business actions."
            )

            st.caption(
                "Independent portfolio prototype. "
                "Not affiliated with any financial institution."
            )

    if not submit:
        return

    if not confirmed:

        st.error(
            "Please confirm that the information is synthetic."
        )

        return

    if not document_valid:

        st.error(
            "Please upload a valid supporting document."
        )

        return

    combined_description = description.strip()

    if document_text:

        sections = []

        if combined_description:

            sections.append(
                "Additional context:\n"
                + combined_description
            )

        sections.append(
            "Supporting document:\n"
            + document_text
        )

        combined_description = "\n\n".join(sections)

    try:

        request = RequestInput(
            employee_name=employee_name,
            department=department or "",
            subject=subject,
            description=combined_description,
            document_name=document_name
        )

    except ValidationError as error:

        st.error(
            "Please check the required request information."
        )

        for issue in error.errors():

            field = str(
                issue["loc"][0]
            ).replace("_", " ").capitalize()

            st.text(
                f'{field}: {issue["msg"]}'
            )

        return

    try:

        case = workflow_engine.submit_request(
            request
        )

    except Exception as error:

        logger.error(
            "Request submission failed: %s",
            type(error).__name__
        )

        st.error(
            "The request could not be saved. "
            "Please check the local database."
        )

        return

    case_id = case["id"]

    result = {
        "case_id": case_id,
        "reference": case["reference"],
        "status": case["status"],
        "analysis_completed": False,
        "processing_failed": False
    }

    # Preserve the submission result before calling Gemini.
    st.session_state.last_submission = result

    st.session_state.selected_case_id = case_id

    if run_analysis:

        try:

            with st.status(
                "Processing request with ClearDesk AI...",
                expanded=True
            ) as progress:

                st.write(
                    "Request registered successfully."
                )

                st.write(
                    "Running classification, policy retrieval "
                    "and recommendation generation."
                )

                processed_case = (
                    workflow_engine.process_case(case_id)
                )

                result["status"] = (
                    processed_case["status"]
                )

                result["analysis_completed"] = True

                progress.update(
                    label="AI analysis completed",
                    state="complete",
                    expanded=False
                )

        except (
            WorkflowProcessingError,
            WorkflowStateError
        ):

            result["processing_failed"] = True

        except Exception as error:

            logger.error(
                "Unexpected processing error for case %s: %s",
                case_id,
                type(error).__name__
            )

            result["processing_failed"] = True

        finally:

            try:

                current_case = (
                    workflow_engine.database.get_case(
                        case_id
                    )
                )

                if current_case:

                    result["status"] = (
                        current_case["status"]
                    )

            except Exception:

                logger.error(
                    "Could not refresh case status."
                )

    st.session_state.last_submission = result

    st.rerun()