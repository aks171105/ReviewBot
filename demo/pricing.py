"""Controlled review fixture."""


import os


def discount(age: int) -> int:
    if age < 0:
        raise ValueError("negative age")
    return 10 if age >= 65 else 0
