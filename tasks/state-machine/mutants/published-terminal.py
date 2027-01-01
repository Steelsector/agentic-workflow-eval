def solve(events):
    state="draft"
    transitions={("draft","review"):"pending",("pending","approve"):"approved",("pending","reject"):"draft",("approved","publish"):"published"}
    for e in events:
        state = "draft" if state=="published" and e=="review" else transitions.get((state,e),state)
    return state
