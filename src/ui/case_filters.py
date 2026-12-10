def filter_cases(df, search="", status="All", category="All", priority="All", exact_reference=False):
    """Apply literal search and filters without modifying the input."""
    filtered = df.copy()
    query = search.strip()
    if exact_reference:
        if not query:
            return filtered.iloc[0:0]
        return filtered[filtered["reference"].str.upper().eq(query.upper()).fillna(False)]
    if query:
        mask = (
            filtered["reference"].str.contains(query, case=False, regex=False, na=False)
            | filtered["subject"].str.contains(query, case=False, regex=False, na=False)
            | filtered["employee_name"].str.contains(query, case=False, regex=False, na=False)
        )
        filtered = filtered[mask]
    for column, value in (("status", status), ("category", category), ("priority", priority)):
        if value != "All":
            filtered = filtered[filtered[column] == value]
    return filtered
