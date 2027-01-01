import cv2
import numpy as np

from comptage import config, run, service


def test_la_commande_demo_fabrique_les_videos_pour_les_sequences_presentes(tmp_path, monkeypatch):
    images, sortie = tmp_path / "images", tmp_path / "videos-demo"
    monkeypatch.setattr(config, "IMAGES_DIR", images)
    monkeypatch.setattr(config, "DEMO_DIR", sortie)
    dossier = images / "MVI_20052"
    dossier.mkdir(parents=True)
    for i in range(1, 6):
        cv2.imwrite(str(dossier / f"img{i:05d}.jpg"), np.full((60, 80, 3), 40 * i, dtype=np.uint8))
    run.demo(max_frames=3)                      # les autres séquences n'ont pas d'images : ignorées
    assert [c.name for c in sortie.iterdir()] == ["jour_MVI_20052.mp4"]
    assert service.video_info(sortie / "jour_MVI_20052.mp4")["images"] == 3


def _metrics():
    return {"main_metric": "erreur_totale", "best": "C0_fond", "reglage": [], "test": ["MVI_1"],
            "results": {"C0_fond": {
                "jour": {"sequences": 1, "reel": 10, "compte": 12, "erreur_totale": 0.2, "biais": 0.2,
                         "rappel": 0.9, "precision": 0.75, "erreur_par_type": {}, "pire_sequence": 0.2},
                "par_condition": {"sunny": {"sequences": 1, "reel": 10, "compte": 12, "erreur_totale": 0.2,
                                            "rappel": 0.9, "precision": 0.75}},
                "sequences": {"MVI_1": {"weather": "sunny", "reel": 10, "compte": 12, "erreur_totale": 0.2,
                                        "par_type": {}}}}}}


def test_resume_json_a_quatre_mesures_par_candidat(tmp_path, monkeypatch):
    import json

    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    run.ecrire_resume(_metrics()["results"])
    resume = json.loads((tmp_path / "resume.json").read_text(encoding="utf-8"))
    assert resume == {"C0_fond": {"jour_erreur_totale": 0.2, "jour_biais": 0.2,
                                  "jour_rappel": 0.9, "jour_precision": 0.75}}


def test_la_commande_resume_ecrit_aussi_resume_json(tmp_path, monkeypatch, capsys):
    import json

    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    (tmp_path / "metrics.json").write_text(json.dumps(_metrics()), encoding="utf-8")
    run.resume()
    assert "C0_fond" in capsys.readouterr().out
    assert (tmp_path / "resume.json").exists()
