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
    c = list(candidates().values())[:4]
    assert [v.use_tracker for v in c] == [False, False, True, True]


def test_les_baselines_gardent_le_seuil_par_defaut():
    c = candidates()
    assert c["C1_yolo_sans_suivi"].conf == c["C2_yolo_bytetrack"].conf == 0.25


def test_seule_la_derniere_version_vote_pour_le_type():
    c = candidates()
    assert [v.vote for v in list(c.values())[:4]] == [False, False, False, True]


def test_c4_n_existe_que_si_le_modele_fine_tune_est_present(tmp_path, monkeypatch):
    from comptage import config
    monkeypatch.setattr(config, "FINETUNED", tmp_path / "absent.pt")
    assert "C4_yolo_finetune" not in candidates()
    poids = tmp_path / "comptage-yolo.pt"
    poids.write_bytes(b"x")
    monkeypatch.setattr(config, "FINETUNED", poids)
    c4 = candidates()["C4_yolo_finetune"]
    assert c4.model == str(poids) and c4.vote and c4.use_tracker and c4.conf == config.CONF


def test_c1_c2_c3_gardent_le_modele_pre_entraine_meme_si_le_fine_tune_existe(tmp_path, monkeypatch):
    from comptage import config
    poids = tmp_path / "comptage-yolo.pt"
    poids.write_bytes(b"x")
    monkeypatch.setattr(config, "FINETUNED", poids)
    c = candidates()
    for nom in ("C1_yolo_sans_suivi", "C2_yolo_bytetrack", "C3_yolo_bytetrack_regle"):
        assert c[nom].model == config.BASE_MODEL


def test_modele_par_defaut_de_l_application(tmp_path, monkeypatch):
    from comptage import config
    monkeypatch.delenv("COMPTAGE_MODEL", raising=False)
    monkeypatch.setattr(config, "FINETUNED", tmp_path / "absent.pt")
    assert config.default_model() == config.BASE_MODEL
    poids = tmp_path / "comptage-yolo.pt"
    poids.write_bytes(b"x")
    monkeypatch.setattr(config, "FINETUNED", poids)
    assert config.default_model() == str(poids)
    monkeypatch.setenv("COMPTAGE_MODEL", "autre.pt")
    assert config.default_model() == "autre.pt"
