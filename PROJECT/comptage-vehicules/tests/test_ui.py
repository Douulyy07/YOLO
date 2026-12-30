from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "ui" / "app.py")


def test_l_interface_previent_quand_l_api_est_arretee(monkeypatch):
    monkeypatch.setenv("COMPTAGE_API_URL", "http://127.0.0.1:9")
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert any("L'API ne répond pas" in e.value for e in at.error)


def test_l_interface_affiche_la_video_en_direct_puis_le_resultat(tmp_path, monkeypatch, petite_video):
    import socket
    import threading
    import time

    import uvicorn

    from comptage import api
    from tests.conftest import faux_detecteur

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    monkeypatch.setenv("COMPTAGE_API_KEY", "cle-de-test")
    monkeypatch.setenv("COMPTAGE_API_URL", f"http://127.0.0.1:{port}")
    app = api.create_app(faux_detecteur([(1, "voiture", 150, 30, 90)]), tmp_path / "ui.db")
    serveur = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    fil = threading.Thread(target=serveur.run, daemon=True)
    fil.start()
    try:
        while not serveur.started:
            time.sleep(0.05)
        at = AppTest.from_file(APP, default_timeout=60).run()
        at.file_uploader[0].upload(petite_video.name, petite_video.read_bytes(), "video/mp4").run()
        assert not at.exception
        at.button[0].click().run()
        assert not at.exception and not at.error
        assert any("1 véhicules comptés" in s.value for s in at.success)
    finally:
        serveur.should_exit = True
        fil.join(timeout=10)


def test_l_interface_propose_les_videos_de_demonstration_avec_leur_ligne(tmp_path, monkeypatch, petite_video):
    import shutil
    import socket
    import threading
    import time

    import uvicorn

    from comptage import api, config
    from tests.conftest import faux_detecteur

    demo = tmp_path / "videos-demo"
    demo.mkdir()
    shutil.copy(petite_video, demo / "jour_MVI_20052.mp4")
    monkeypatch.setattr(config, "DEMO_DIR", demo)
    monkeypatch.setitem(config.LINES, "MVI_20052", ((480, 202), (955, 202)))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    monkeypatch.setenv("COMPTAGE_API_KEY", "cle-de-test")
    monkeypatch.setenv("COMPTAGE_API_URL", f"http://127.0.0.1:{port}")
    app = api.create_app(faux_detecteur([(1, "voiture", 150, 30, 90)]), tmp_path / "demo.db")
    serveur = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    fil = threading.Thread(target=serveur.run, daemon=True)
    fil.start()
    try:
        while not serveur.started:
            time.sleep(0.05)
        at = AppTest.from_file(APP, default_timeout=60).run()
        assert not at.exception
        assert at.radio[0].value == "Vidéo de démonstration"
        assert at.selectbox[0].value.name == "jour_MVI_20052.mp4"
        assert at.slider[0].value == 0.37                    # ligne de MVI_20052 : 202 / 540
        at.button[0].click().run()
        assert not at.exception and not at.error
        assert any("1 véhicules comptés" in s.value for s in at.success)
    finally:
        serveur.should_exit = True
        fil.join(timeout=10)
