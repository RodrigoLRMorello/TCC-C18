from src.selected import classify


def test_classify_positive() -> None:
    assert classify(1) == "positive"
