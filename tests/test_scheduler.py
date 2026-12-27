import pytest

from backend.scheduler import topological_sort


def test_single_job():
    assert topological_sort({"A": []}) == ["A"]


def test_linear_dependencies():
    graph = {
        "A": [],
        "B": ["A"],
        "C": ["B"]
    }

    assert topological_sort(graph) == ["A", "B", "C"]


def test_branching_dependencies():
    graph = {
        "A": [],
        "B": ["A"],
        "C": ["A"],
        "D": ["B", "C"]
    }

    order = topological_sort(graph)

    assert len(order) == 4
    assert set(order) == set(graph)

    for job, dependencies in graph.items():
        for dependency in dependencies:
            assert order.index(dependency) < order.index(job)


def test_cycle_detection():
    with pytest.raises(ValueError):
        topological_sort({"A": ["B"], "B": ["A"]})


def test_unknown_dependency():
    with pytest.raises(ValueError):
        topological_sort({"A": ["B"]})


def test_independent_jobs():
    graph = {"A": [], "B": [], "C": []}

    order = topological_sort(graph)

    assert len(order) == 3
    assert set(order) == set(graph)


def test_empty_graph():
    assert topological_sort({}) == []
