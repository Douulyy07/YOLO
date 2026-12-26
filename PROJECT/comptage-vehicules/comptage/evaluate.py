"""Métriques : erreur de comptage, biais, précision et rappel des passages."""
from comptage import config
from comptage.counting import totals


def relative_error(counted, real) -> float:
    """|compté - réel| / réel. Si réel = 0 : 0 quand on compte 0, sinon l'infini."""
    if real == 0:
        return 0.0 if counted == 0 else float("inf")
    return abs(counted - real) / real


def bias(counted, real) -> float:
    """(compté - réel) / réel : positif si on sur-compte, négatif si on sous-compte."""
    if real == 0:
        return 0.0 if counted == 0 else float("inf")
    return (counted - real) / real


def match_events(pred, ref, tol=None):
    """Associe chaque passage réel à au plus un passage détecté (même type, même sens, à `tol` secondes).

    Un passage détecté de type « inconnu » ou de sens 0 (baselines) est compatible avec tout.
    Renvoie (tp, fp, fn).
    """
    tol = config.TOLERANCE_S if tol is None else tol
    libres = list(range(len(pred)))
    tp = 0
    for r in sorted(ref, key=lambda e: e["t"]):
        meilleur, ecart = None, None
        for i in libres:
            p = pred[i]
            if p["type"] not in ("inconnu", r["type"]):
                continue
            if p["sens"] not in (0, r["sens"]):
                continue
            d = abs(p["t"] - r["t"])
            if d <= tol and (ecart is None or d < ecart):
                meilleur, ecart = i, d
        if meilleur is not None:
            libres.remove(meilleur)
            tp += 1
    return tp, len(pred) - tp, len(ref) - tp


def evaluate_sequence(pred, ref) -> dict:
    """Compare les passages détectés aux passages réels pour une séquence."""
    tp, fp, fn = match_events(pred, ref)
    cp, cr = totals(pred), totals(ref)
    res = {"reel": cr["total"], "compte": cp["total"],
           "erreur_totale": round(relative_error(cp["total"], cr["total"]), 3),
           "biais": round(bias(cp["total"], cr["total"]), 3),
           "tp": tp, "fp": fp, "fn": fn, "par_type": {}}
    if "inconnu" not in cp["par_type"]:
        # pas de catégorie moto dans UA-DETRAC : on ne peut pas mesurer leur erreur
        for t in (set(cr["par_type"]) | set(cp["par_type"])) - {"moto"}:
            reel, compte = cr["par_type"].get(t, 0), cp["par_type"].get(t, 0)
            res["par_type"][t] = {"reel": reel, "compte": compte,
                                  "erreur": round(relative_error(compte, reel), 3)}
    return res


def summarize(results) -> dict:
    """Résumé sur plusieurs séquences : on additionne les comptes avant de calculer les erreurs."""
    reel = sum(r["reel"] for r in results)
    compte = sum(r["compte"] for r in results)
    tp = sum(r["tp"] for r in results)
    fp = sum(r["fp"] for r in results)
    fn = sum(r["fn"] for r in results)
    par_type = {}
    for r in results:
        for t, v in r["par_type"].items():
            acc = par_type.setdefault(t, {"reel": 0, "compte": 0})
            acc["reel"] += v["reel"]
            acc["compte"] += v["compte"]
    return {
        "sequences": len(results), "reel": reel, "compte": compte,
        "erreur_totale": round(relative_error(compte, reel), 3),
        "biais": round(bias(compte, reel), 3),
        "rappel": round(tp / (tp + fn), 3) if tp + fn else 0.0,
        "precision": round(tp / (tp + fp), 3) if tp + fp else 0.0,
        "erreur_par_type": {t: round(relative_error(v["compte"], v["reel"]), 3)
                            for t, v in par_type.items()},
        "pire_sequence": max((r["erreur_totale"] for r in results
                              if r["reel"] >= config.MIN_PASSAGES_POURCENT), default=0.0),
    }
