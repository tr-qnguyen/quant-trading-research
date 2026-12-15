import pytest

from research.costs import stop_width as sw


def test_cost_drag_falls_with_stop_width_and_matches_the_formula():
    extra = [sw.drag(w, 1.5, 0.003, 0.0, 24)[0] for w in sw.WIDTHS]
    assert all(a > b for a, b in zip(extra, extra[1:]))
    fill, stop = 100 * 1.0001, 99.0 - max(0.0002 * 99.0, 0.1 * 0.3)
    loss = fill - stop + 0.0005 * fill + 0.0005 * stop
    assert sw.drag(1.0, 1.5, 0.003, 0.0, 24)[0] == pytest.approx(loss / 1.0 - 1)
    _, rr, be = sw.drag(100.0, 1.5, 0.0, 0.0, 24)                 # costs negligible against a huge stop
    assert rr == pytest.approx(1.5, abs=0.01) and be == pytest.approx(0.4, abs=0.01)
