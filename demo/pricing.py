"""Controlled review fixture."""


def discount(age: int) -> int:
    if age < 0:
        raise ValueError("negative age")
    return 10 if age >= 65 else 0


def read_prices(path: str) -> str:
    return open(path, encoding="utf-8").read()
