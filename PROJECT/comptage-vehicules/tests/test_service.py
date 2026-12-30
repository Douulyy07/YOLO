import pytest

from comptage import config, service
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


def test_le_flux_donne_une_image_annotee_par_image_traitee_puis_le_resultat(petite_video):
    detecteur = faux_detecteur([(1, "voiture", 150, 30, 90)])
    morceaux = list(service.analyse_video_flux(petite_video, detecteur, annoter=True, afficher_un_sur=1))
    images = [m for m in morceaux if m["type"] == "image"]
    assert len(images) == IMAGES and morceaux[-1]["type"] == "fin"
    assert images[0]["jpeg"][:2] == b"\xff\xd8"                    # un vrai JPEG
    assert images[0]["total"] == 0 and images[-1]["total"] == 1     # le compteur monte pendant l'analyse
    assert images[-1]["par_type"] == {"voiture": 1}


def test_le_flux_donne_le_meme_resultat_que_l_analyse_normale(petite_video):
    detecteur = faux_detecteur([(1, "voiture", 150, 30, 90), (2, "bus", 120, 30, 90)])
    normal = service.analyse_video(petite_video, detecteur)
    direct = list(service.analyse_video_flux(petite_video, detecteur, annoter=True))[-1]["resultat"]
    for cle in ("total", "par_type", "par_type_sens", "events", "images_traitees", "ligne"):
        assert direct[cle] == normal[cle]


def test_sans_annoter_le_flux_ne_produit_que_le_resultat(petite_video):
    morceaux = list(service.analyse_video_flux(petite_video, faux_detecteur([])))
    assert [m["type"] for m in morceaux] == ["fin"]


def test_on_peut_n_afficher_qu_une_image_sur_trois_sans_changer_le_comptage(petite_video):
    detecteur = faux_detecteur([(1, "voiture", 150, 30, 90)])
    morceaux = list(service.analyse_video_flux(petite_video, detecteur, annoter=True, afficher_un_sur=3))
    images = [m for m in morceaux if m["type"] == "image"]
    assert [m["numero"] for m in images] == list(range(1, IMAGES + 1, 3))      # 1, 4, 7, ...
    assert morceaux[-1]["resultat"]["total"] == service.analyse_video(petite_video, detecteur)["total"] == 1


def test_videos_demo_liste_les_videos_du_dossier(tmp_path):
    assert service.videos_demo(tmp_path / "absent") == []
    for nom in ("nuit_MVI_39821.mp4", "jour_MVI_20052.MP4", "LISEZMOI.md"):
        (tmp_path / nom).write_bytes(b"x")
    assert [c.name for c in service.videos_demo(tmp_path)] == ["jour_MVI_20052.MP4", "nuit_MVI_39821.mp4"]


def test_reglage_ligne_retrouve_la_ligne_d_une_sequence_connue(monkeypatch):
    monkeypatch.setitem(config.LINES, "MVI_00001", ((480, 270), (960, 270)))
    assert service.reglage_ligne("nuit_MVI_00001.mp4") == (0.5, 0.5, 1.0)     # hauteur, x_min, x_max


def test_reglage_ligne_ignore_ce_qu_il_ne_sait_pas_placer(monkeypatch):
    monkeypatch.setitem(config.LINES, "MVI_00002", ((300, 0), (300, 540)))    # ligne verticale
    assert service.reglage_ligne("MVI_00002.mp4") is None
    assert service.reglage_ligne("MVI_99999.mp4") is None                      # séquence inconnue
    assert service.reglage_ligne("ma_video.mp4") is None
