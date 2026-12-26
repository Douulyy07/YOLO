"""Analyse d'une vidéo : détection, suivi, comptage à la ligne."""
import math
import time

from comptage import config
from comptage.counting import LineCounter, totals


def video_info(chemin) -> dict:
    """Cadence, nombre d'images et taille d'une vidéo. Lève ValueError si elle est illisible."""
    import cv2

    cap = cv2.VideoCapture(str(chemin))
    try:
        if not cap.isOpened():
            raise ValueError("vidéo illisible")
        fps = cap.get(cv2.CAP_PROP_FPS)
        info = {"fps": fps if fps and not math.isnan(fps) and fps > 0 else float(config.FPS),
                "images": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
                "largeur": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                "hauteur": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))}
    finally:
        cap.release()
    if info["largeur"] <= 0 or info["hauteur"] <= 0:
        raise ValueError("vidéo illisible")
    return info


def premiere_image(chemin):
    """Première image d'une vidéo (tableau BGR), ou None si elle ne se lit pas."""
    import cv2

    cap = cv2.VideoCapture(str(chemin))
    try:
        ok, image = cap.read()
    finally:
        cap.release()
    return image if ok else None


def images_en_video(images, sortie, fps=None):
    """Assemble des images (une séquence UA-DETRAC, par exemple) en une vidéo mp4."""
    from pathlib import Path

    import cv2

    fps = fps or config.FPS
    sortie = Path(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    ecrivain = None
    for chemin in images:
        image = cv2.imread(str(chemin))
        if image is None:
            continue
        if ecrivain is None:
            h, w = image.shape[:2]
            ecrivain = cv2.VideoWriter(str(sortie), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
        ecrivain.write(image)
    if ecrivain is None:
        raise ValueError("aucune image lisible")
    ecrivain.release()
    return sortie


def ligne_en_pixels(ligne_rel, largeur, hauteur):
    """Ligne donnée en fractions de l'image -> deux points en pixels."""
    (x1, y1), (x2, y2) = ligne_rel
    if not all(0.0 <= v <= 1.0 for v in (x1, y1, x2, y2)):
        raise ValueError("la ligne doit être donnée en fractions de l'image, entre 0 et 1")
    if (x1, y1) == (x2, y2):
        raise ValueError("la ligne est réduite à un point")
    return ((x1 * largeur, y1 * hauteur), (x2 * largeur, y2 * hauteur))


def analyse_video(chemin, detecteur=None, ligne_rel=None, conf=None, iou=None, stride=None,
                  max_images=None) -> dict:
    """Compte les véhicules qui franchissent la ligne dans une vidéo.

    detecteur : fonction (chemin, conf, iou, stride) -> itérable de (numéro d'image, détections).
                Par défaut YOLO + ByteTrack ; les tests donnent un faux détecteur.
    """
    debut = time.perf_counter()
    info = video_info(chemin)
    ligne = ligne_en_pixels(ligne_rel or config.LINE_REL, info["largeur"], info["hauteur"])
    if detecteur is None:
        from comptage.detect import iter_video_detections as detecteur
    conf = config.CONF if conf is None else conf
    iou = config.IOU if iou is None else iou

    compteur = LineCounter(ligne[0], ligne[1], None, vote=True)
    traitees = 0
    for num, detections in detecteur(chemin, conf, iou, stride):
        if max_images and num > max_images:
            break
        traitees += 1
        t = (num - 1) / info["fps"]
        for tid, groupe, boite in detections:
            if tid is not None:
                compteur.update(t, tid, groupe, boite)

    resume = totals(compteur.events)
    return {**info,
            "ligne": [[round(v, 1) for v in ligne[0]], [round(v, 1) for v in ligne[1]]],
            "images_traitees": traitees,
            "duree_s": round(info["images"] / info["fps"], 2),
            "temps_calcul_s": round(time.perf_counter() - debut, 2),
            "events": compteur.events,
            "total": resume["total"],
            "par_type": resume["par_type"],
            "par_type_sens": resume["par_type_sens"]}
