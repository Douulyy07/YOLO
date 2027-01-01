"""Commandes du projet, depuis la racine :

    python -m comptage.run prepare      # comptage de référence pour chaque séquence annotée
    python -m comptage.run evaluate     # compare C0..C3 sur les séquences de test
    (options : --every 6 pour une séquence sur 6, --only C2_yolo_bytetrack C3_yolo_bytetrack_regle)
    python -m comptage.run suivi        # enregistre les résultats dans MLflow (facultatif)
    (les étapes prepare puis evaluate sont aussi décrites dans dvc.yaml : « dvc repro » les relance)
    python -m comptage.run tovideo MVI_20011    # séquence d'images -> vidéo mp4 (pour l'API)
    python -m comptage.run annotate MVI_20011   # vidéo annotée (boîtes, identifiants, ligne, compteurs)
    python -m comptage.run demo                 # les vidéos de démonstration du dossier videos-demo
"""
import argparse
import json

import pandas as pd

from comptage import config
from comptage.candidates import candidates
from comptage.data import (
    load_reference,
    parse_sequence_xml,
    pick_sequences,
    reference_events,
    save_reference,
    split_sequences,
)
from comptage.evaluate import evaluate_sequence, summarize
from comptage.pipeline import list_images, run_candidate


def prepare() -> None:
    fichiers = sorted(config.ANNOS_DIR.glob("*.xml"))
    if not fichiers:
        raise SystemExit(f"Aucune annotation trouvée dans {config.ANNOS_DIR} (voir README).")
    for xml in fichiers:
        if not (config.IMAGES_DIR / xml.stem).is_dir():
            continue  # annotation sans images téléchargées : on l'ignore
        parsed = parse_sequence_xml(xml)
        events = reference_events(parsed, config.line_for(parsed["name"]), config.ROI)
        save_reference(parsed, events)
        print(f'{parsed["name"]} : {len(events)} passages, météo = {parsed["weather"]}')


def evaluate(max_seq=None, every=None, only=None) -> None:
    noms = sorted(p.stem for p in config.REF_DIR.glob("*.json")
                  if (config.IMAGES_DIR / p.stem).is_dir())
    if not noms:
        raise SystemExit("Pas de comptage de référence : lancez d'abord « prepare ».")
    reglage, test = split_sequences(noms)
    test = pick_sequences(test, every, max_seq)
    refs = {n: load_reference(n) for n in test}
    print(f"{len(test)} séquences de test : {', '.join(test)}")

    choisis = candidates()
    if only:
        inconnus = [n for n in only if n not in choisis]
        if inconnus:
            raise SystemExit(f"Candidat inconnu : {inconnus}. Choix : {list(choisis)}")
        choisis = {n: c for n, c in choisis.items() if n in only}

    chemin = config.RESULTS_DIR / "metrics.json"
    resultats = {}
    if chemin.exists():      # on garde les candidats déjà évalués sur les mêmes séquences de test
        ancien = json.loads(chemin.read_text(encoding="utf-8"))
        if ancien.get("test") == test:
            resultats = ancien["results"]
    for nom, cand in choisis.items():
        par_seq = {}
        for seq in test:
            pred = run_candidate(cand, seq)
            par_seq[seq] = evaluate_sequence(pred, refs[seq]["events"])
            par_seq[seq]["weather"] = refs[seq]["weather"]
        jour = [r for r in par_seq.values() if r["weather"] in config.DAY_WEATHER]
        resultats[nom] = {"jour": summarize(jour),
                          "par_condition": {w: summarize([r for r in par_seq.values()
                                                          if r["weather"] == w])
                                            for w in sorted({r["weather"] for r in par_seq.values()
                                                             if r["weather"]})},
                          "sequences": par_seq}
        print(f"{nom} terminé")

    tableau = pd.DataFrame({n: r["jour"] for n, r in resultats.items()}).T
    tableau = tableau[["sequences", "reel", "compte", config.MAIN_METRIC, "biais", "rappel", "precision"]]
    tableau = tableau.sort_values(config.MAIN_METRIC)
    print(tableau.to_string())
    best = tableau.index[0]
    print(f"\nMeilleur selon {config.MAIN_METRIC} : {best}")

    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.RESULTS_DIR / "metrics.json", "w", encoding="utf-8") as f:
        json.dump({"main_metric": config.MAIN_METRIC, "best": best, "reglage": reglage,
                   "test": test, "results": resultats}, f, indent=2, ensure_ascii=False)
    ecrire_resume(resultats)


def ecrire_resume(resultats) -> None:
    """results/resume.json : quatre mesures par candidat (pour « dvc metrics show »)."""
    from comptage.suivi import RESUME, mesures_du_candidat

    resume = {}
    for nom, r in resultats.items():
        m = mesures_du_candidat(r)
        resume[nom] = {k: m[k] for k in RESUME if k in m}
    with open(config.RESULTS_DIR / "resume.json", "w", encoding="utf-8") as f:
        json.dump(resume, f, indent=2, ensure_ascii=False)


def exportyolo(stride=5) -> None:
    """Prépare le jeu de données du fine-tuning (séquences de réglage seulement) et le met dans un zip."""
    from comptage.finetune import export_dataset

    r = export_dataset(stride=stride)
    print(f"{len(r['sequences'])} séquences de réglage, dont {len(r['validation'])} pour la validation")
    print(f"images : {r['images']['train']} pour l'entraînement, {r['images']['val']} pour la validation")
    print(f"Fichier à envoyer sur Colab : {r['zip']}")


def resume() -> None:
    """Relit results/metrics.json et affiche les résultats par condition, par séquence et par type.

    Écrit aussi results/resume.json (le petit fichier de mesures suivi par DVC)."""
    chemin = config.RESULTS_DIR / "metrics.json"
    if not chemin.exists():
        raise SystemExit("Pas de résultats : lancez d'abord « evaluate ».")
    data = json.loads(chemin.read_text(encoding="utf-8"))
    for nom, r in data["results"].items():
        print(f"\n=== {nom} ===")
        print("Par condition (réel / compté / erreur / rappel / précision) :")
        for cond, s in r["par_condition"].items():
            print(f"  {cond:8} {s['sequences']} seq  {s['reel']:4} / {s['compte']:4}  "
                  f"erreur {s['erreur_totale']:.3f}  rappel {s['rappel']:.3f}  "
                  f"précision {s['precision']:.3f}")
        print("Par séquence :")
        for seq, v in sorted(r["sequences"].items()):
            print(f"  {seq}  {v['weather']:7}  réel {v['reel']:3}  compté {v['compte']:3}  "
                  f"erreur {v['erreur_totale']:.3f}")
        print("Par type de véhicule, jour (réel / compté) :")
        par_type = {}
        for v in r["sequences"].values():
            if v["weather"] in config.DAY_WEATHER:
                for t, c in v["par_type"].items():
                    a = par_type.setdefault(t, [0, 0])
                    a[0] += c["reel"]
                    a[1] += c["compte"]
        for t, (re, co) in par_type.items():
            err = abs(co - re) / re if re else 0
            print(f"  {t:12} {re:4} / {co:4}  erreur {err:.3f}")
    ecrire_resume(data["results"])


def suivi() -> None:
    """Enregistre les résultats de results/metrics.json dans MLflow (facultatif)."""
    from comptage.suivi import enregistrer

    adresse = enregistrer()
    print(f"\nPour voir les résultats : python -m mlflow ui --backend-store-uri {adresse}")
    print("puis ouvrir http://localhost:5000")


def annotate(seq, max_frames=None) -> None:
    """Vidéo annotée d'une séquence, avec YOLO + ByteTrack et notre ligne de comptage."""
    from comptage.detect import iter_detections
    from comptage.visualize import annotate_sequence

    images = list_images(seq)
    if not images:
        raise SystemExit(f"Aucune image pour {seq} dans {config.IMAGES_DIR / seq}")
    if max_frames:
        images = images[:max_frames]
    sortie = config.RESULTS_DIR / "annotated" / f"{seq}.mp4"
    detections = iter_detections(images, True, config.CONF, config.IOU)
    events = annotate_sequence(images, detections, sortie, line=config.line_for(seq))
    print(f"{len(events)} passages comptés. Vidéo : {sortie}")


def ligne(sequences, ecrire=False, orientation="auto") -> None:
    """Propose une ligne pour chaque séquence, d'après les annotations, et dessine-la sur une image."""
    import cv2

    from comptage.data import suggest_line

    if list(sequences) == ["toutes"]:
        sequences = sorted(p.stem for p in config.ANNOS_DIR.glob("*.xml")
                           if (config.IMAGES_DIR / p.stem).is_dir())
    dossier = config.RESULTS_DIR / "lignes"
    dossier.mkdir(parents=True, exist_ok=True)
    trouvees = {}
    sans_ligne = []
    for seq in sequences:
        xml = config.ANNOS_DIR / f"{seq}.xml"
        images = list_images(seq)
        if not xml.exists() or not images:
            print(f"{seq} : annotations ou images introuvables")
            continue
        image = cv2.imread(str(images[0]))
        hauteur, largeur = image.shape[:2]
        parsed = parse_sequence_xml(xml)
        proposition = suggest_line(parsed, largeur, hauteur, orientation=orientation)
        if proposition is None:
            print(f"{seq} : aucun endroit où passent assez de véhicules assez gros")
            sans_ligne.append(seq)
            continue
        (a, b) = proposition["ligne"]
        passages = len(reference_events(parsed, (a, b), config.ROI))
        cv2.line(image, a, b, (255, 255, 255), 3)
        cv2.imwrite(str(dossier / f"{seq}.jpg"), image)
        trouvees[seq] = [list(a), list(b)]
        print(f"{seq} : ligne {proposition['orientation']} {a} -> {b}, {passages} passages de référence "
              f"(boîtes de {proposition['hauteur_boite_mediane']} px)")
        if passages < config.MIN_PASSAGES_POURCENT:
            print(f"   attention : moins de {config.MIN_PASSAGES_POURCENT} passages, séquence peu utile")
    if sans_ligne:
        print(f"Sans ligne proposée ({len(sans_ligne)}) : {', '.join(sans_ligne)}")
        print("Pour celles-là, la ligne par défaut reste utilisée.")
    if ecrire and trouvees:
        chemin = config.LIGNES_JSON
        existantes = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}
        existantes.update(trouvees)
        chemin.write_text(json.dumps(existantes, indent=2), encoding="utf-8")
        print(f"{len(trouvees)} lignes enregistrées dans {chemin.name}. Relancez prepare.")
    elif trouvees:
        print(f"Images à regarder dans {dossier}. Si c'est bon, relancez avec --ecrire.")


def tovideo(seq, max_frames=None) -> None:
    """Fabrique une vidéo mp4 à partir d'une séquence d'images (pour essayer l'API et l'interface)."""
    from comptage.service import images_en_video

    images = list_images(seq)
    if not images:
        raise SystemExit(f"Aucune image pour {seq} dans {config.IMAGES_DIR / seq}")
    if max_frames:
        images = images[:max_frames]
    sortie = images_en_video(images, config.RESULTS_DIR / "videos" / f"{seq}.mp4")
    print(f"Vidéo : {sortie}")


# Vidéos de démonstration : (étiquette dans le nom du fichier, séquence UA-DETRAC).
# On ne prend que des séquences de test dont la ligne est horizontale (l'interface ne place que ça).
DEMOS = (("jour", "MVI_20052"), ("jour_dense", "MVI_40191"), ("nuit", "MVI_39821"),
         ("pluie", "MVI_40903"), ("nuit_difficile", "MVI_40991"))


def demo(max_frames=400) -> None:
    """Fabrique les vidéos de démonstration dans le dossier videos-demo (jour, nuit, pluie...)."""
    from comptage.service import images_en_video

    for etiquette, seq in DEMOS:
        images = list_images(seq)
        if not images:
            print(f"{seq} : aucune image dans {config.IMAGES_DIR / seq}, vidéo ignorée")
            continue
        sortie = images_en_video(images[:max_frames], config.DEMO_DIR / f"{etiquette}_{seq}.mp4")
        print(f"Vidéo : {sortie}")


def main() -> None:
    parser = argparse.ArgumentParser()
    commandes = ["prepare", "evaluate", "annotate", "tovideo", "demo", "ligne", "resume",
                 "exportyolo", "suivi"]
    parser.add_argument("commande", choices=commandes)
    parser.add_argument("sequence", nargs="*",
                        help="nom de la séquence (annotate, tovideo) ou plusieurs (ligne)")
    parser.add_argument("--orientation", choices=["auto", "horizontale", "verticale"], default="auto",
                        help="ligne : forcer l'orientation de la ligne (par défaut : choix automatique)")
    parser.add_argument("--stride", type=int, default=5, help="exportyolo : garder une image sur N")
    parser.add_argument("--ecrire", action="store_true", help="ligne : enregistrer les lignes proposées")
    parser.add_argument("--max-seq", type=int, default=None, help="limiter le nombre de séquences de test")
    parser.add_argument("--every", type=int, default=None,
                        help="prendre une séquence de test sur N (mélange les conditions)")
    parser.add_argument("--only", nargs="+", default=None,
                        help="ne lancer que ces candidats, par exemple C2_yolo_bytetrack")
    parser.add_argument("--max-frames", type=int, default=None,
                        help="limiter le nombre d'images (annotate, tovideo ; demo : 400 par défaut)")
    args = parser.parse_args()
    if args.commande == "prepare":
        prepare()
    elif args.commande == "resume":
        resume()
    elif args.commande == "suivi":
        suivi()
    elif args.commande == "exportyolo":
        exportyolo(args.stride)
    elif args.commande == "demo":
        demo(args.max_frames or 400)
    elif args.commande == "evaluate":
        evaluate(args.max_seq, args.every, args.only)
    else:
        if not args.sequence:
            raise SystemExit("Donnez le nom d'une séquence, par exemple : annotate MVI_20011")
        if args.commande == "ligne":
            ligne(args.sequence, args.ecrire, args.orientation)
        elif args.commande == "tovideo":
            tovideo(args.sequence[0], args.max_frames)
        else:
            annotate(args.sequence[0], args.max_frames)


if __name__ == "__main__":
    main()
