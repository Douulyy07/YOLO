import pytest

from comptage import service
from tests.conftest import IMAGES, faux_detecteur


def test_video_info_lit_la_cadence_et_la_taille(petite_video):
    info = service.video_info(petite_video)
    assert (info["largeur"], info["hauteur"], info["images"]) == (200, 100, IMAGES)
    assert info["fps"] == pytest.approx(10)


def test_une_video_illisible_est_refusee(tmp_path):
    faux = tmp_path / "faux.mp4"
    faux.write_bytes(b"ce n'est pas une video")
    with pytest.raises(ValueError):
        service.video_info(faux)


def test_un_vehicule_qui_traverse_la_ligne_est_compte(petite_video):
    detecteur = faux_detecteur([(1, "voiture", 150, 30, 90)])
    r = service.analyse_video(petite_video, detecteur)
    assert r["total"] == 1
    assert r["par_type"] == {"voiture": 1}
    assert r["ligne"] == [[68.0, 56.0], [200.0, 56.0]]


def test_un_vehicule_qui_ne_traverse_pas_n_est_pas_compte(petite_video):
    detecteur = faux_detecteur([(1, "voiture", 150, 10, 40)])
    assert service.analyse_video(petite_video, detecteur)["total"] == 0


def test_un_vehicule_hors_de_la_ligne_n_est_pas_compte(petite_video):
    detecteur = faux_detecteur([(1, "voiture", 20, 30, 90)])   # à gauche du début de la ligne
    assert service.analyse_video(petite_video, detecteur)["total"] == 0


def test_la_ligne_doit_etre_dans_l_image(petite_video):
    with pytest.raises(ValueError):
        service.analyse_video(petite_video, faux_detecteur([]), ligne_rel=((0, 1.5), (1, 1.5)))
    with pytest.raises(ValueError):
        service.analyse_video(petite_video, faux_detecteur([]), ligne_rel=((0.5, 0.5), (0.5, 0.5)))


def test_le_type_est_le_plus_frequent_sur_la_trajectoire(petite_video):
    def detecteur(chemin, conf, iou, stride):
        for num in range(1, IMAGES + 1):
            y = 30 + 60 * (num - 1) / (IMAGES - 1)
            groupe = "bus" if num == IMAGES else "voiture"      # un seul faux "bus" à la fin
            yield num, [(1, groupe, (140, y - 20, 160, y))]
    assert service.analyse_video(petite_video, detecteur)["par_type"] == {"voiture": 1}


def test_images_en_video_puis_premiere_image(tmp_path):
    import cv2
    import numpy as np

    images = []
    for i in range(5):
        chemin = tmp_path / f"img{i:05d}.jpg"
        cv2.imwrite(str(chemin), np.full((60, 80, 3), 50 * i, dtype=np.uint8))
        images.append(chemin)
    video = service.images_en_video(images, tmp_path / "sortie" / "v.mp4", fps=5)
    info = service.video_info(video)
    assert (info["largeur"], info["hauteur"], info["images"]) == (80, 60, 5)
    assert service.premiere_image(video).shape[:2] == (60, 80)


def test_images_en_video_sans_image_lisible(tmp_path):
    with pytest.raises(ValueError):
        service.images_en_video([tmp_path / "absente.jpg"], tmp_path / "v.mp4")
