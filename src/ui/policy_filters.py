from src.policy_retriever import Policy


def filter_policies(policies: list[Policy], query: str = "", category: str = "All categories") -> list[Policy]:
    """Literal, case-insensitive search over validated policy content."""
    query = query.strip().casefold()
    return [policy for policy in policies
            if (category == "All categories" or policy.model_dump(mode="json")["category"] == category)
            and query in " ".join([policy.policy_id, policy.title, policy.department,
                                   *policy.required_information, *policy.rules]).casefold()]
