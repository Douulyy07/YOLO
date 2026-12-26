"""Sortie visuelle : vidéo annotée avec les boîtes, les identifiants, la ligne et les compteurs."""
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

from comptage import config
from comptage.counting import LineCounter, totals
from comptage.geometry import bottom_center

POLICE = cv2.FONT_HERSHEY_SIMPLEX
BLEU = (200, 70, 20)       # BGR : boîte d'un véhicule pas encore compté
VERT = (60, 190, 60)       # véhicule déjà compté
BLANC = (255, 255, 255)
JAUNE = (0, 215, 255)      # trajectoires
TYPES = ("voiture", "bus", "poids_lourd", "moto")


def _etiquette(img, texte, x, y, couleur):
    (w, h), _ = cv2.getTextSize(texte, POLICE, 0.45, 1)
    cv2.rectangle(img, (x, y - h - 6), (x + w + 6, y), couleur, -1)
    cv2.putText(img, texte, (x + 3, y - 4), POLICE, 0.45, BLANC, 1, cv2.LINE_AA)


def _panneau(img, comptes):
    """Petit tableau des compteurs en haut à gauche : type, total (sens 1 / sens 2)."""
    lignes = [f'total : {comptes["total"]}']
    for t in TYPES:
        n = comptes["par_type"].get(t, 0)
        if n:
            s1 = comptes["par_type_sens"].get(f"{t}|1", 0)
            s2 = comptes["par_type_sens"].get(f"{t}|-1", 0)
            lignes.append(f"{t} : {n}  ({s1}/{s2})")
    h = 10 + 20 * len(lignes)
    fond = img.copy()
    cv2.rectangle(fond, (5, 5), (230, 5 + h), (0, 0, 0), -1)
    cv2.addWeighted(fond, 0.55, img, 0.45, 0, img)
    for i, texte in enumerate(lignes):
        cv2.putText(img, texte, (12, 25 + 20 * i), POLICE, 0.5, BLANC, 1, cv2.LINE_AA)


def draw_frame(img, dets, line, counted_ids, comptes, roi=None, trails=None):
    """Dessine une image annotée (renvoie une copie)."""
    out = img.copy()
    if roi:
        cv2.polylines(out, [np.array(roi, dtype=np.int32)], True, (0, 255, 255), 1)
    if trails:
        for pts in trails.values():
            if len(pts) > 1:
                cv2.polylines(out, [np.array(pts, dtype=np.int32)], False, JAUNE, 1, cv2.LINE_AA)
    cv2.line(out, tuple(int(v) for v in line[0]), tuple(int(v) for v in line[1]), BLANC, 2)
    for tid, groupe, box in dets:
        x1, y1, x2, y2 = (int(v) for v in box)
        couleur = VERT if tid in counted_ids else BLEU
        cv2.rectangle(out, (x1, y1), (x2, y2), couleur, 2)
        _etiquette(out, f"#{tid}" if tid is not None else groupe, x1, y1, couleur)
    _panneau(out, comptes)
    return out


def annotate_sequence(images, detections, out_path, line=None, roi=None, fps=None, stride=None):
    """Écrit la vidéo annotée et renvoie les passages comptés.

    images     : liste des chemins d'images de la séquence
    detections : itérable de (numéro d'image, [(id, type, boîte), ...]), comme detect.iter_detections
    """
    line = line or config.LINE
    roi = roi if roi is not None else config.ROI
    fps = fps or config.FPS
    stride = stride or config.FRAME_STRIDE
    counter = LineCounter(line[0], line[1], roi)
    trails = defaultdict(list)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    writer, derniere = None, None
    for num, dets in detections:
        img = cv2.imread(str(images[num - 1]))
        t = (num - 1) / fps
        for tid, groupe, box in dets:
            if tid is None:
                continue
            counter.update(t, tid, groupe, box)
            trails[tid] = (trails[tid] + [bottom_center(box)])[-40:]
        derniere = draw_frame(img, dets, line, counter.counted, totals(counter.events), roi, trails)
        if writer is None:
            h, w = derniere.shape[:2]
            writer = cv2.VideoWriter(str(out_path), cv2.VideoWriter_fourcc(*"mp4v"),
                                     fps / stride, (w, h))
        writer.write(derniere)
    if writer is not None:
        writer.release()
        cv2.imwrite(str(out_path.with_suffix(".png")), derniere)   # dernière image, pour le rapport
    return counter.events
