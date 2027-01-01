def solve(events):
    state="draft"
    transitions={("draft","review"):"pending",("pending","approve"):"approved",("pending","reject"):"draft",("approved","publish"):"published"}
    for e in events:
        state = transitions.get((state,e),state)
    return state
