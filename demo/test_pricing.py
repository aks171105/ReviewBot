import pytest
from pricing import discount


@pytest.mark.parametrize("age,value", [(64, 0), (65, 10), (80, 10)])
def test_discount(age, value):
    assert discount(age) == value


def test_negative():
    with pytest.raises(ValueError):
        discount(-1)
