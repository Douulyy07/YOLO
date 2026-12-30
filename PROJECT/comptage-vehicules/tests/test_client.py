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


def test_le_client_suit_l_analyse_en_direct(client, petite_video):
    messages = list(client.envoyer_en_direct("essai.mp4", petite_video.read_bytes(), 0.56, 0.34, 1.0))
    images = [m for m in messages if m["type"] == "image"]
    assert images and images[0]["jpeg"][:2] == b"\xff\xd8"          # décodé : de vrais octets JPEG
    assert messages[-1]["type"] == "fin" and messages[-1]["resultat"]["total"] == 1
    assert client.analyse(messages[-1]["resultat"]["id"])["total"] == 1


def test_le_client_remonte_les_refus_du_flux(client):
    with pytest.raises(ErreurApi, match="400"):
        list(client.envoyer_en_direct("notes.txt", b"texte", 0.56, 0.34, 1.0))
    client.cle = "mauvaise"
    with pytest.raises(ErreurApi, match="401"):
        list(client.envoyer_en_direct("essai.mp4", b"x", 0.56, 0.34, 1.0))
