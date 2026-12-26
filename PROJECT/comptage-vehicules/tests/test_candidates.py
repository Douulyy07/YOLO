from comptage.candidates import candidates


def test_la_premiere_version_est_la_baseline_la_plus_simple():
    premier = next(iter(candidates().values()))
    assert premier.kind == "fond"
    assert not premier.use_tracker


def test_au_moins_trois_versions_avec_des_noms_differents():
    c = candidates()
    assert len(c) >= 3
    assert len({v.name for v in c.values()}) == len(c)


def test_le_suivi_est_ajoute_progressivement():
    c = list(candidates().values())
    assert [v.use_tracker for v in c] == [False, False, True, True]


def test_les_baselines_gardent_le_seuil_par_defaut():
    c = candidates()
    assert c["C1_yolo_sans_suivi"].conf == c["C2_yolo_bytetrack"].conf == 0.25


def test_seule_la_derniere_version_vote_pour_le_type():
    c = candidates()
    assert [v.vote for v in c.values()] == [False, False, False, True]
