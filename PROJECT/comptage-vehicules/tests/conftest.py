import cv2
import numpy as np
import pytest

IMAGES, LARGEUR, HAUTEUR, FPS = 30, 200, 100, 10   # la ligne par défaut est vers y = 56


@pytest.fixture
def petite_video(tmp_path):
    """Une vidéo grise de 30 images : seul le nombre d'images et la taille comptent ici."""
    chemin = tmp_path / "essai.mp4"
    ecrivain = cv2.VideoWriter(str(chemin), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (LARGEUR, HAUTEUR))
    for _ in range(IMAGES):
        ecrivain.write(np.full((HAUTEUR, LARGEUR, 3), 120, dtype=np.uint8))
    ecrivain.release()
    return chemin


def faux_detecteur(trajets):
    """Faux YOLO : chaque trajet est (id, type, x, y_debut, y_fin) et descend en ligne droite."""
    def detecteur(chemin, conf, iou, stride):
        for num in range(1, IMAGES + 1):
            dets = []
            for tid, groupe, x, y0, y1 in trajets:
                y = y0 + (y1 - y0) * (num - 1) / (IMAGES - 1)
                dets.append((tid, groupe, (x - 10, y - 20, x + 10, y)))
            yield num, dets
    return detecteur
