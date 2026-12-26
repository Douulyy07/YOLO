from comptage import storage

RESULTAT = {"fps": 10.0, "images": 30, "largeur": 200, "hauteur": 100, "ligne": [[68, 56], [200, 56]],
            "total": 3, "par_type": {"voiture": 2, "bus": 1}, "duree_s": 3.0, "temps_calcul_s": 1.5,
            "events": [{"t": 1.0, "id": 1, "type": "voiture", "sens": 1},
                       {"t": 20.0, "id": 2, "type": "voiture", "sens": -1},
                       {"t": 75.0, "id": 3, "type": "bus", "sens": 1}]}


def test_on_retrouve_une_analyse_enregistree():
    conn = storage.connecter(":memory:")
    i = storage.enregistrer(conn, "a.mp4", RESULTAT)
    a = storage.lire(conn, i)
    assert (a["nom_fichier"], a["total"], a["par_type"]) == ("a.mp4", 3, {"voiture": 2, "bus": 1})
    assert len(storage.passages(conn, i)) == 3


def test_une_analyse_inconnue_renvoie_none():
    assert storage.lire(storage.connecter(":memory:"), 99) is None


def test_les_passages_sont_comptes_par_minute_et_par_type():
    conn = storage.connecter(":memory:")
    i = storage.enregistrer(conn, "a.mp4", RESULTAT)
    assert storage.passages_par_minute(conn, i) == [
        {"minute": 0, "type": "voiture", "n": 2}, {"minute": 1, "type": "bus", "n": 1}]


def test_les_statistiques_resument_les_analyses():
    conn = storage.connecter(":memory:")
    assert storage.statistiques(conn)["analyses"] == 0
    storage.enregistrer(conn, "a.mp4", RESULTAT)
    storage.enregistrer(conn, "b.mp4", RESULTAT)
    s = storage.statistiques(conn)
    assert (s["analyses"], s["vehicules_comptes"], s["images_par_seconde"]) == (2, 6, 20.0)
