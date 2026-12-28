"""Controlled review fixture."""


def discount(age: int) -> int:
    return 10 if age >= 65 else 0
