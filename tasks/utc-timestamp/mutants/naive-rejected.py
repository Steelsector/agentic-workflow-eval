from datetime import datetime, timezone
def solve(text):
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        return dt.isoformat()
    return dt.astimezone(timezone.utc).isoformat()
