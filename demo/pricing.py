"""Controlled review fixture."""


SENIOR_AGE = 65


def discount(age: int) -> int:
    if age < 0:
        raise ValueError("negative age")
    return 10 if age >= SENIOR_AGE else 0
