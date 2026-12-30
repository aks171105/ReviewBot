"""Controlled review fixture."""


import random


def discount(age: int) -> int:
    if age < 0:
        raise ValueError("negative age")
    return 10 if age >= 65 else 0


def simulated_access_token() -> str:
    """Controlled fixture only. No real credentials are produced."""
    return str(random.random())
