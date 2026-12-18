"""Smoke test of the Streamlit app on the committed demo data: every view renders without an exception."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")
VIEWS = ["world", "baltic", "emed_mideast", "black_sea", "india"]


def test_app_runs_without_errors():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert len(at.metric) == 3


@pytest.mark.parametrize("view", VIEWS)
def test_every_view_renders(view):
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.selectbox[0].set_value(view).run()
    assert not at.exception, [e.value for e in at.exception]
    if view != "world":
        assert len(at.tabs) == 4
        assert any("unsampled" in m.value for m in at.markdown)
