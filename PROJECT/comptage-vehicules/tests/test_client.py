import pytest
from fastapi.testclient import TestClient

from comptage import api
from comptage.client import ClientApi, ErreurApi
from tests.conftest import faux_detecteur


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("COMPTAGE_API_KEY", "cle-de-test")
    serveur = TestClient(api.create_app(faux_detecteur([(1, "voiture", 150, 30, 90)]), tmp_path / "c.db"))
    return ClientApi("http://testserver", "cle-de-test", http=serveur)


def test_le_client_envoie_une_video_et_relit_l_analyse(client, petite_video):
    resultat = client.envoyer("essai.mp4", petite_video.read_bytes(), 0.56, 0.34, 1.0)
    assert resultat["total"] == 1
    assert client.analyse(resultat["id"])["nom_fichier"] == "essai.mp4"
    assert [a["id"] for a in client.analyses()] == [resultat["id"]]
    assert client.stats()["analyses"] == 1
    assert client.sante()["status"] == "ok"


def test_le_client_remonte_le_message_de_l_api(client):
    with pytest.raises(ErreurApi, match="404"):
        client.analyse(99)


def test_le_client_refuse_une_mauvaise_cle(client):
    client.cle = "mauvaise"
    with pytest.raises(ErreurApi, match="401"):
        client.stats()


def test_le_client_signale_une_api_injoignable():
    with pytest.raises(ErreurApi, match="injoignable"):
        ClientApi("http://127.0.0.1:9", "x").sante()
