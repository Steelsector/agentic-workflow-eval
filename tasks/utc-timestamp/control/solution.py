from datetime import datetime, timezone
def solve(text):
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        raise ValueError("no offset")
    return dt.astimezone(timezone.utc).isoformat()
