import cv2
import numpy as np

from comptage.visualize import annotate_sequence, draw_frame

LIGNE = ((0, 100), (200, 100))


def image_noire(tmp_path, nom):
    chemin = tmp_path / nom
    cv2.imwrite(str(chemin), np.zeros((150, 200, 3), np.uint8))
    return chemin


def test_la_ligne_et_les_boites_sont_dessinees():
    img = np.zeros((150, 200, 3), np.uint8)
    comptes = {"total": 0, "par_type": {}, "par_type_sens": {}}
    out = draw_frame(img, [(7, "voiture", (50, 20, 90, 60))], LIGNE, set(), comptes)
    assert out.shape == img.shape
    assert img.sum() == 0                       # l'image d'origine n'est pas modifiée
    assert out[100, 150].tolist() == [255, 255, 255]      # la ligne est blanche
    assert out[40, 50].tolist() != [0, 0, 0]               # le bord de la boîte est dessiné


def test_video_annotee(tmp_path):
    images = [image_noire(tmp_path, f"img{i:05d}.jpg") for i in range(1, 5)]
    positions = [60, 90, 110, 130]      # un véhicule qui descend et franchit la ligne y = 100
    detections = [(i + 1, [(1, "voiture", (80, y - 20, 120, y))]) for i, y in enumerate(positions)]
    sortie = tmp_path / "sortie" / "seq.mp4"
    events = annotate_sequence(images, iter(detections), sortie, line=LIGNE, roi=None, fps=25)
    assert len(events) == 1 and events[0]["type"] == "voiture"
    assert sortie.exists() and sortie.stat().st_size > 0
    assert sortie.with_suffix(".png").exists()
