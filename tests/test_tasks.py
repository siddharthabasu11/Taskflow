import pytest

from backend.tasks import execute_task


def test_sum():
    result = execute_task("sum", {"numbers": [1, 2, 3]})
    assert result == {"sum": 6}


def test_negative_numbers():
    result = execute_task("sum", {"numbers": [-10, 5, 2]})
    assert result == {"sum": -3}


def test_empty_numbers():
    result = execute_task("sum", {"numbers": []})
    assert result == {"sum": 0}


def test_sleep():
    result = execute_task("sleep", {"seconds": 0.01})
    assert result == {"duration": 0.01}


def test_invalid_sum():
    with pytest.raises(TypeError):
        execute_task("sum", {"numbers": [1, "invalid", 3]})


def test_unknown_task():
    with pytest.raises(ValueError):
        execute_task("unknown", {})
