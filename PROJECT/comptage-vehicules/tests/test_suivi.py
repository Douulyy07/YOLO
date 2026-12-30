import json

import pytest

from comptage import config, run, suivi
from comptage.evaluate import evaluate_sequence, summarize

mlflow = pytest.importorskip("mlflow")


def _passages(n, type_="voiture"):
    return [{"t": float(i * 3), "type": type_, "sens": 1} for i in range(n)]


def _resultats():
    """Même forme que results/metrics.json, fabriquée avec les vraies fonctions d'évaluation."""
    ref = _passages(10)
    sequences = {}
    for seq, n, meteo in (("MVI_1", 10, "cloudy"), ("MVI_2", 9, "sunny"), ("MVI_3", 7, "rainy")):
        res = evaluate_sequence(_passages(n), ref)
        res["weather"] = meteo
        sequences[seq] = res
    jour = [r for r in sequences.values() if r["weather"] in config.DAY_WEATHER]
    conditions = {w: summarize([r for r in sequences.values() if r["weather"] == w])
                  for w in ("cloudy", "rainy", "sunny")}
    return {"main_metric": "erreur_totale", "best": "C0_fond", "reglage": ["MVI_0"],
            "test": list(sequences),
            "results": {"C0_fond": {"jour": summarize(jour), "par_condition": conditions,
                                    "sequences": sequences}}}


def test_mesures_aplaties_avec_jour_et_conditions():
    m = suivi.mesures_du_candidat(_resultats()["results"]["C0_fond"])
    assert m["jour_reel"] == 20.0
    assert m["jour_compte"] == 19.0
    assert m["rainy_erreur_totale"] == pytest.approx(0.3)
    assert "sunny_rappel" in m and "jour_erreur_voiture" in m


def test_enregistrer_cree_un_run_par_candidat(tmp_path):
    chemin = tmp_path / "metrics.json"
    chemin.write_text(json.dumps(_resultats()), encoding="utf-8")
    adresse = suivi.enregistrer(chemin, dossier=tmp_path)
    mlflow.set_tracking_uri(adresse)
    runs = mlflow.search_runs(experiment_names=[suivi.NOM_EXPERIENCE])
    assert list(runs["tags.mlflow.runName"]) == ["C0_fond"]
    assert runs["metrics.jour_compte"].iloc[0] == 19.0
    assert runs["params.sequences_test"].iloc[0] == "3"
    assert (tmp_path / "mlflow.db").exists()


def test_sans_resultats_message_clair(tmp_path):
    with pytest.raises(SystemExit, match="evaluate"):
        suivi.enregistrer(tmp_path / "absent.json", dossier=tmp_path)


def test_commande_suivi(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    (tmp_path / "metrics.json").write_text(json.dumps(_resultats()), encoding="utf-8")
    run.suivi()
    sortie = capsys.readouterr().out
    assert "C0_fond enregistré" in sortie
    assert "mlflow ui" in sortie
