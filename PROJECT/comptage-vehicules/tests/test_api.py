import pytest
from fastapi.testclient import TestClient

from comptage import api
from tests.conftest import faux_detecteur

CLE = {"X-API-Key": "cle-de-test"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("COMPTAGE_API_KEY", "cle-de-test")
    detecteur = faux_detecteur([(1, "voiture", 150, 30, 90), (2, "bus", 120, 30, 90)])
    return TestClient(api.create_app(detecteur, tmp_path / "test.db"))


def envoyer(client, chemin, nom=None, **champs):
    with open(chemin, "rb") as f:
        return client.post("/v1/analyses", headers=CLE, data=champs,
                           files={"video": (nom or chemin.name, f, "video/mp4")})


def test_health_est_public(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_sans_cle_ou_avec_une_mauvaise_cle_on_est_refuse(client):
    assert client.get("/v1/stats").status_code == 401
    assert client.get("/v1/stats", headers={"X-API-Key": "autre"}).status_code == 401


def test_sans_cle_configuree_le_serveur_refuse_tout(tmp_path, monkeypatch):
    monkeypatch.delenv("COMPTAGE_API_KEY", raising=False)
    c = TestClient(api.create_app(None, tmp_path / "x.db"))
    assert c.get("/v1/stats", headers=CLE).status_code == 503


def test_envoyer_une_video_renvoie_les_comptes(client, petite_video):
    r = envoyer(client, petite_video)
    assert r.status_code == 200
    corps = r.json()
    assert corps["total"] == 2 and corps["par_type"] == {"voiture": 1, "bus": 1}
    assert corps["nom_fichier"] == "essai.mp4"


def test_une_analyse_envoyee_se_relit(client, petite_video):
    i = envoyer(client, petite_video).json()["id"]
    assert [a["id"] for a in client.get("/v1/analyses", headers=CLE).json()] == [i]
    detail = client.get(f"/v1/analyses/{i}", headers=CLE).json()
    assert detail["total"] == 2 and len(detail["passages"]) == 2
    minutes = client.get(f"/v1/analyses/{i}/minutes", headers=CLE).json()
    assert sum(m["n"] for m in minutes) == 2


def test_une_analyse_inconnue_donne_404(client):
    assert client.get("/v1/analyses/99", headers=CLE).status_code == 404
    assert client.get("/v1/analyses/99/minutes", headers=CLE).status_code == 404


def test_un_format_non_accepte_donne_400(client, tmp_path):
    texte = tmp_path / "notes.txt"
    texte.write_text("pas une vidéo")
    assert envoyer(client, texte).status_code == 400


def test_une_video_illisible_donne_400(client, tmp_path):
    faux = tmp_path / "faux.mp4"
    faux.write_bytes(b"pas une video")
    assert envoyer(client, faux).status_code == 400


def test_une_ligne_hors_de_l_image_donne_400(client, petite_video):
    assert envoyer(client, petite_video, ligne_y="1.5").status_code == 400


def test_une_video_trop_grosse_donne_413(client, petite_video, monkeypatch):
    monkeypatch.setattr(api, "TAILLE_MAX_MO", 0)
    assert envoyer(client, petite_video).status_code == 413


def test_les_stats_suivent_les_analyses(client, petite_video):
    assert client.get("/v1/stats", headers=CLE).json()["analyses"] == 0
    envoyer(client, petite_video)
    s = client.get("/v1/stats", headers=CLE).json()
    assert s["analyses"] == 1 and s["vehicules_comptes"] == 2


# Tests de comportement : ce que le système doit faire, quel que soit le détail du calcul.
def test_plus_de_vehicules_qui_traversent_donne_un_total_plus_grand(tmp_path, monkeypatch, petite_video):
    monkeypatch.setenv("COMPTAGE_API_KEY", "cle-de-test")
    totaux = []
    for trajets in ([(1, "voiture", 150, 30, 90)],
                    [(1, "voiture", 150, 30, 90), (2, "voiture", 120, 30, 90)]):
        c = TestClient(api.create_app(faux_detecteur(trajets), tmp_path / f"{len(trajets)}.db"))
        totaux.append(envoyer(c, petite_video).json()["total"])
    assert totaux[0] < totaux[1]


def test_le_meme_vehicule_n_est_compte_qu_une_fois_meme_s_il_revient(tmp_path, monkeypatch, petite_video):
    monkeypatch.setenv("COMPTAGE_API_KEY", "cle-de-test")

    def va_et_vient(chemin, conf, iou, stride):
        ys = [30, 40, 70, 80, 70, 40, 30, 70, 80]          # traverse, repart, retraverse
        for num, y in enumerate(ys, start=1):
            yield num, [(1, "voiture", (140, y - 20, 160, y))]
    c = TestClient(api.create_app(va_et_vient, tmp_path / "v.db"))
    assert envoyer(c, petite_video).json()["total"] == 1


def envoyer_en_direct(client, chemin, **champs):
    with open(chemin, "rb") as f:
        return client.post("/v1/analyses/flux", headers=CLE, data=champs,
                           files={"video": (chemin.name, f, "video/mp4")})


def test_le_flux_envoie_les_images_puis_le_resultat_enregistre(client, petite_video):
    import json

    r = envoyer_en_direct(client, petite_video)
    assert r.status_code == 200
    messages = [json.loads(ligne) for ligne in r.text.splitlines()]
    assert [m["type"] for m in messages].count("image") == 10       # une image sur trois
    assert messages[-1]["type"] == "fin"
    assert messages[-1]["resultat"]["total"] == 2
    i = messages[-1]["resultat"]["id"]
    assert client.get(f"/v1/analyses/{i}", headers=CLE).json()["total"] == 2   # bien en base


def test_le_flux_est_refuse_sans_cle(client, petite_video):
    with open(petite_video, "rb") as f:
        r = client.post("/v1/analyses/flux", files={"video": ("essai.mp4", f, "video/mp4")})
    assert r.status_code == 401


def test_le_flux_refuse_comme_l_analyse_normale(client, petite_video, tmp_path, monkeypatch):
    texte = tmp_path / "notes.txt"
    texte.write_text("pas une vidéo")
    assert envoyer_en_direct(client, texte).status_code == 400
    faux = tmp_path / "faux.mp4"
    faux.write_bytes(b"pas une video")
    assert envoyer_en_direct(client, faux).status_code == 400
    assert envoyer_en_direct(client, petite_video, ligne_y="1.5").status_code == 400
    monkeypatch.setattr(api, "TAILLE_MAX_MO", 0)
    assert envoyer_en_direct(client, petite_video).status_code == 413


def test_une_panne_pendant_le_flux_est_signalee_dans_le_flux(tmp_path, monkeypatch, petite_video):
    import json

    monkeypatch.setenv("COMPTAGE_API_KEY", "cle-de-test")

    def en_panne(chemin, conf, iou, stride):
        raise RuntimeError("modèle introuvable")
        yield
    c = TestClient(api.create_app(en_panne, tmp_path / "p.db"))
    messages = [json.loads(ligne) for ligne in envoyer_en_direct(c, petite_video).text.splitlines()]
    assert messages[-1] == {"type": "erreur", "detail": "modèle introuvable"}
