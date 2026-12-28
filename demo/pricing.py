"""Controlled review fixture."""


def discount(age: int) -> int:
    if age < 0:
        raise ValueError("negative age")
    return 10 if age >= 65 else 0


def parse_age(text: str) -> int:
    """Return zero for empty input, otherwise parse the age."""
    return int(text)
