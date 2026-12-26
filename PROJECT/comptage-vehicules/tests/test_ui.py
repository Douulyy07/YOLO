from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "ui" / "app.py")


def test_l_interface_previent_quand_l_api_est_arretee(monkeypatch):
    monkeypatch.setenv("COMPTAGE_API_URL", "http://127.0.0.1:9")
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert any("L'API ne répond pas" in e.value for e in at.error)
