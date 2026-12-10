import streamlit as st
from src.policy_retriever import policy_retriever, PolicyRetrievalError
from src.ui.policy_filters import filter_policies
from src.ui.components import page_header, metric_card, empty_state


def render():
    page_header("Policy Library", "Inspect the fictional rules used to ground AI recommendations.", "Workspace / Policy Library")
    st.info("Synthetic enterprise policies only. These are not HSBC policies or regulatory advice.")
    try:
        policies = policy_retriever.load_policies()
    except PolicyRetrievalError:
        st.error("The policy library could not be loaded. Check the local policy files.")
        return
    categories = sorted({p.model_dump(mode="json")["category"] for p in policies})
    left, right = st.columns(2)
    with left:
        metric_card("Loaded policies", len(policies), "Validated local policy records")
    with right:
        metric_card("Cross-category policies", sum(p.category == "All" for p in policies), "Applicable across request categories")
    if not any(p.category == "All" for p in policies):
        st.error("Mandatory cross-category governance policy is missing.")
    left, right = st.columns([2, 1])
    with left:
        query = st.text_input("Search policies", placeholder="Policy ID, title, department or rule")
    with right:
        category = st.selectbox("Category", ["All categories", *categories], format_func=lambda v: "All (cross-category)" if v == "All" else v)
    matches = filter_policies(policies, query, category)
    st.caption(f"Showing {len(matches)} of {len(policies)} policies")
    if not matches:
        empty_state("No matching policies", "Try a different search or category.")
    for policy in matches:
        with st.expander(f"{policy.policy_id} — {policy.title}", expanded=len(matches) == 1):
            st.caption(f"Category: {policy.model_dump(mode='json')['category']} | Department: {policy.department}")
            st.subheader("Required information")
            if not policy.required_information:
                st.caption("No additional fields specified by this policy.")
            for item in policy.required_information:
                st.text(f"• {item}")
            st.subheader("Policy rules")
            for i, rule in enumerate(policy.rules, 1):
                st.text(f"{i}. {rule}")
    st.caption("Policy IDs in AI assessments identify retrieved policies, not proof of correct interpretation.")
