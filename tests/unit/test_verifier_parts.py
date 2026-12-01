from verifier.project import diff
from verifier.verify import _deep_diff


def test_deep_diff_tolerates_float_noise_only():
    assert _deep_diff({"a": [1.0, {"b": 2.004}]}, {"a": [1.0, {"b": 2.0}]}) == []
    assert _deep_diff({"a": 1.0}, {"a": 1.01}) == [".a: 1.0 vs 1.01"]
    assert _deep_diff({"a": [1]}, {"a": [1, 2]}) == [".a: 1 vs 2 entries"]


def test_project_diff_treats_missing_as_zero():
    assert diff({"x": 1.0}, {"x": 1.0, "y": 0.0}) == []
    assert diff({"x": 1.0}, {}) == [("x", 1.0, 0.0)]
