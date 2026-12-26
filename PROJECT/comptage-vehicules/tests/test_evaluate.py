import math

from comptage.evaluate import bias, evaluate_sequence, match_events, relative_error, summarize


def ev(t, type_="voiture", sens=1):
    return {"t": t, "id": None, "type": type_, "sens": sens}


def test_erreur_relative():
    assert relative_error(90, 100) == 0.1
    assert relative_error(110, 100) == 0.1
    assert relative_error(0, 0) == 0.0
    assert math.isinf(relative_error(3, 0))


def test_biais_signe():
    assert bias(90, 100) == -0.1
    assert bias(120, 100) == 0.2


def test_appariement_dans_la_tolerance():
    ref = [ev(1.0), ev(5.0)]
    pred = [ev(1.4), ev(9.0)]
    assert match_events(pred, ref, tol=1.0) == (1, 1, 1)    # tp, fp, fn


def test_un_passage_detecte_ne_sert_qu_une_fois():
    ref = [ev(1.0), ev(1.2)]
    pred = [ev(1.1)]
    assert match_events(pred, ref, tol=1.0) == (1, 0, 1)


def test_type_et_sens_doivent_correspondre():
    ref = [ev(1.0, "bus", 1)]
    assert match_events([ev(1.0, "voiture", 1)], ref)[0] == 0
    assert match_events([ev(1.0, "bus", -1)], ref)[0] == 0
    assert match_events([ev(1.0, "bus", 1)], ref)[0] == 1


def test_baselines_sans_sens_ni_type():
    ref = [ev(1.0, "bus", 1)]
    assert match_events([ev(1.0, "inconnu", 0)], ref)[0] == 1


def test_evaluate_sequence():
    ref = [ev(1), ev(3), ev(5, "bus")]
    pred = [ev(1.1), ev(3.1)]
    res = evaluate_sequence(pred, ref)
    assert res["reel"] == 3 and res["compte"] == 2
    assert res["erreur_totale"] == round(1 / 3, 3)
    assert res["biais"] == round(-1 / 3, 3)
    assert res["par_type"]["bus"]["erreur"] == 1.0


def test_les_motos_ne_sont_pas_evaluees_par_type():
    res = evaluate_sequence([ev(1, "moto")], [ev(1)])
    assert "moto" not in res["par_type"]


def test_summarize_additionne_avant_de_calculer():
    a = evaluate_sequence([ev(1)], [ev(1), ev(2)])           # compte 1 sur 2
    b = evaluate_sequence([ev(1), ev(2), ev(3)], [ev(1)])    # compte 3 sur 1
    s = summarize([a, b])
    assert s["reel"] == 3 and s["compte"] == 4
    assert s["erreur_totale"] == round(1 / 3, 3)


def test_pire_sequence_ignore_les_sequences_trop_courtes():
    from comptage.evaluate import summarize

    def seq(reel, compte):
        return {"reel": reel, "compte": compte, "tp": 0, "fp": 0, "fn": 0, "par_type": {},
                "erreur_totale": abs(compte - reel) / reel if reel else float("inf")}

    r = summarize([seq(0, 2), seq(3, 6), seq(20, 22)])
    assert r["pire_sequence"] == 0.1
