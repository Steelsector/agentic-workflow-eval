def retry(operation, attempts=3):
    for _ in range(attempts + 1):
        try:
            return operation()
        except TimeoutError:
            pass
    return None
