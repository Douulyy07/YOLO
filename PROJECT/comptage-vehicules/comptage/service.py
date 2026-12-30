"""Analyse d'une vidéo : détection, suivi, comptage à la ligne."""
import math
import re
import time
from collections import defaultdict
from pathlib import Path

from comptage import config
from comptage.counting import LineCounter, totals
from comptage.geometry import bottom_center

EXTENSIONS_VIDEO = {".mp4", ".avi", ".mov", ".mkv", ".webm"}


def videos_demo(dossier=None):
    """Vidéos de démonstration (dossier videos-demo) : liste de chemins triés par nom."""
    dossier = Path(dossier or config.DEMO_DIR)
    if not dossier.is_dir():
        return []
    return sorted(c for c in dossier.iterdir() if c.suffix.lower() in EXTENSIONS_VIDEO)


def reglage_ligne(nom_fichier):
    """Réglage de la ligne (hauteur, x_min, x_max) en fractions de l'image pour une vidéo dont le nom
    contient une séquence connue (par exemple nuit_MVI_39821.mp4). None si on ne la connaît pas ou si
    sa ligne n'est pas horizontale (l'interface ne place que des lignes horizontales)."""
    trouve = re.search(r"MVI_\d+", str(nom_fichier))
    if not trouve or trouve.group(0) not in config.LINES:
        return None
    (x1, y1), (x2, y2) = config.LINES[trouve.group(0)]
    if y1 != y2:
        return None
    largeur, hauteur = config.TAILLE_UA_DETRAC
    return (round(min(max(y1 / hauteur, 0.05), 0.95), 2),
            round(min(max(min(x1, x2) / largeur, 0.0), 1.0), 2),
            round(min(max(max(x1, x2) / largeur, 0.0), 1.0), 2))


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


class _LecteurImages:
    """Relit la vidéo en parallèle du détecteur, pour récupérer l'image portant un numéro donné."""

    def __init__(self, chemin):
        import cv2

        self.cap = cv2.VideoCapture(str(chemin))
        self.lues = 0
        self.image = None

    def image_numero(self, num):
        while self.lues < num:
            ok, image = self.cap.read()
            if not ok:
                return None
            self.lues += 1
            self.image = image
        return self.image

    def fermer(self):
        self.cap.release()


def _en_jpeg(image, largeur_max=480, qualite=65):
    """Image annotée -> octets JPEG, réduite pour rester légère à envoyer."""
    import cv2

    h, w = image.shape[:2]
    if w > largeur_max:
        image = cv2.resize(image, (largeur_max, int(h * largeur_max / w)), interpolation=cv2.INTER_AREA)
    ok, tampon = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, qualite])
    return tampon.tobytes() if ok else b""


def analyse_video_flux(chemin, detecteur=None, ligne_rel=None, conf=None, iou=None, stride=None,
                       max_images=None, annoter=False, afficher_un_sur=None):
    """Comme analyse_video, mais image par image : produit des dictionnaires au fil de l'analyse.

    - {"type": "image", "numero", "images", "total", "par_type", "jpeg"} pour une image traitée sur
      `afficher_un_sur` (seulement si annoter=True ; "jpeg" est l'image avec les cadres, la ligne et
      les compteurs). Le comptage, lui, utilise toutes les images ;
    - {"type": "fin", "resultat": {...}} à la fin, avec le même résultat que analyse_video.
    """
    from comptage.visualize import draw_frame

    debut = time.perf_counter()
    info = video_info(chemin)
    ligne = ligne_en_pixels(ligne_rel or config.LINE_REL, info["largeur"], info["hauteur"])
    if detecteur is None:
        from comptage.detect import iter_video_detections as detecteur
    conf = config.CONF if conf is None else conf
    iou = config.IOU if iou is None else iou

    compteur = LineCounter(ligne[0], ligne[1], None, vote=True)
    un_sur = max(1, afficher_un_sur or config.AFFICHAGE_UN_SUR)
    lecteur = _LecteurImages(chemin) if annoter else None
    traces = defaultdict(list)
    traitees = 0
    try:
        for num, detections in detecteur(chemin, conf, iou, stride):
            if max_images and num > max_images:
                break
            traitees += 1
            t = (num - 1) / info["fps"]
            for tid, groupe, boite in detections:
                if tid is not None:
                    compteur.update(t, tid, groupe, boite)
                    traces[tid] = (traces[tid] + [bottom_center(boite)])[-40:]
            if lecteur is not None and (traitees - 1) % un_sur == 0:
                image = lecteur.image_numero(num)
                if image is not None:
                    comptes = totals(compteur.events)
                    dessin = draw_frame(image, detections, ligne, compteur.counted, comptes,
                                        None, traces)
                    yield {"type": "image", "numero": num, "images": info["images"],
                           "total": comptes["total"], "par_type": comptes["par_type"],
                           "jpeg": _en_jpeg(dessin)}
    finally:
        if lecteur is not None:
            lecteur.fermer()

    resume = totals(compteur.events)
    yield {"type": "fin", "resultat": {
        **info,
        "ligne": [[round(v, 1) for v in ligne[0]], [round(v, 1) for v in ligne[1]]],
        "images_traitees": traitees,
        "duree_s": round(info["images"] / info["fps"], 2),
        "temps_calcul_s": round(time.perf_counter() - debut, 2),
        "events": compteur.events,
        "total": resume["total"],
        "par_type": resume["par_type"],
        "par_type_sens": resume["par_type_sens"]}}


def analyse_video(chemin, detecteur=None, ligne_rel=None, conf=None, iou=None, stride=None,
                  max_images=None) -> dict:
    """Compte les véhicules qui franchissent la ligne dans une vidéo.

    detecteur : fonction (chemin, conf, iou, stride) -> itérable de (numéro d'image, détections).
                Par défaut YOLO + ByteTrack ; les tests donnent un faux détecteur.
    """
    for morceau in analyse_video_flux(chemin, detecteur, ligne_rel, conf, iou, stride, max_images):
        if morceau["type"] == "fin":
            return morceau["resultat"]
