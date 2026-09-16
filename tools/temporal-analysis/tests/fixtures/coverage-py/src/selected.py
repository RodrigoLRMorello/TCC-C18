def classify(value: int) -> str:
    if value > 0:
        return "positive"
    return "non-positive"  # pragma: no cover


def never_called() -> str:
    return "not called"
