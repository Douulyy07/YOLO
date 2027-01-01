"""Suivi des expériences avec MLflow (facultatif).

On relit results/metrics.json (créé par « evaluate ») et on enregistre chaque candidat
(C0, C1, ...) comme un « run » MLflow : ses réglages, ses mesures, et le fichier de résultats.
Ça ne refait aucun calcul : l'application et l'image Docker n'en dépendent pas.
"""
import json
from dataclasses import asdict

from comptage import __version__, config

NOM_EXPERIENCE = "comptage-vehicules"
MESURES_JOUR = ("reel", "compte", "erreur_totale", "biais", "rappel", "precision", "pire_sequence")
MESURES_CONDITION = ("reel", "compte", "erreur_totale", "rappel", "precision")
RESUME = ("jour_erreur_totale", "jour_biais", "jour_rappel", "jour_precision")   # results/resume.json


def adresse_base(dossier=None) -> str:
    """Adresse de la base MLflow : un fichier SQLite dans results/ (déjà ignoré par git)."""
    dossier = config.RESULTS_DIR if dossier is None else dossier
    return f"sqlite:///{(dossier / 'mlflow.db').resolve().as_posix()}"


def _reglages(nom) -> dict:
    """Réglages du candidat (type, suivi, seuils...), tels que définis dans candidates.py."""
    from comptage.candidates import candidates

    cand = candidates().get(nom)
    if cand is None:
        return {}
    r = {k: v for k, v in asdict(cand).items() if k != "name"}
    r["model"] = str(r["model"]).replace("\\", "/").split("/")[-1] if r["model"] else "défaut"
    return r


def mesures_du_candidat(resultat) -> dict:
    """Aplatit les résultats d'un candidat en {nom_de_mesure: valeur}."""
    m = {f"jour_{k}": resultat["jour"][k] for k in MESURES_JOUR if k in resultat["jour"]}
    for cond, s in resultat["par_condition"].items():
        for k in MESURES_CONDITION:
            m[f"{cond}_{k}"] = s[k]
    for t, e in resultat["jour"].get("erreur_par_type", {}).items():
        m[f"jour_erreur_{t}"] = e
    return {k: float(v) for k, v in m.items()}


def enregistrer(chemin=None, dossier=None) -> str:
    """Envoie les résultats dans MLflow. Renvoie l'adresse de la base."""
    try:
        import mlflow
    except ImportError:
        raise SystemExit("MLflow n'est pas installé. Tapez : python -m pip install mlflow") from None

    chemin = (config.RESULTS_DIR / "metrics.json") if chemin is None else chemin
    if not chemin.exists():
        raise SystemExit("Pas de résultats : lancez d'abord « evaluate ».")
    data = json.loads(chemin.read_text(encoding="utf-8"))

    dossier = config.RESULTS_DIR if dossier is None else dossier
    dossier.mkdir(parents=True, exist_ok=True)
    adresse = adresse_base(dossier)
    mlflow.set_tracking_uri(adresse)
    if mlflow.get_experiment_by_name(NOM_EXPERIENCE) is None:
        fichiers = (dossier / "mlartifacts").resolve().as_uri()
        mlflow.create_experiment(NOM_EXPERIENCE, artifact_location=fichiers)
    mlflow.set_experiment(NOM_EXPERIENCE)

    for nom, resultat in data["results"].items():
        with mlflow.start_run(run_name=nom):
            mlflow.set_tags({"version": __version__, "metrique_principale": data["main_metric"]})
            mlflow.log_params({**_reglages(nom), "sequences_test": len(data["test"]),
                               "sequences_reglage": len(data["reglage"]), "seed": config.SEED})
            mlflow.log_metrics(mesures_du_candidat(resultat))
            mlflow.log_artifact(str(chemin))
        print(f"{nom} enregistré")
    return adresse
