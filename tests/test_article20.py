import numpy as np
import pytest

from lab.live import state
from research.article20 import run as a20


def test_interval_score_width_plus_penalty_outside():
    assert a20.interval_score(-1.0, 1.0, 0.5, 0.9) == pytest.approx(2.0)
    assert a20.interval_score(-1.0, 1.0, 1.5, 0.9) == pytest.approx(2.0 + 2 / 0.1 * 0.5)


def test_scaling_start_variance_equals_scaling_paths():
    pool = np.random.default_rng(1).standard_t(5, 5000)
    pf = np.linspace(0.5, 2, 50)
    a = state.simulate(1e-5, pf, pool, 200, np.random.default_rng(9))
    b = state.simulate(1e-5 * 2.25, pf, pool, 200, np.random.default_rng(9))
    assert np.allclose(b, 1.5 * a)
