import cv2
import numpy as np

from comptage import config, run, service


def test_la_commande_demo_fabrique_les_videos_pour_les_sequences_presentes(tmp_path, monkeypatch):
    images, sortie = tmp_path / "images", tmp_path / "videos-demo"
    monkeypatch.setattr(config, "IMAGES_DIR", images)
    monkeypatch.setattr(config, "DEMO_DIR", sortie)
    dossier = images / "MVI_20052"
    dossier.mkdir(parents=True)
    for i in range(1, 6):
        cv2.imwrite(str(dossier / f"img{i:05d}.jpg"), np.full((60, 80, 3), 40 * i, dtype=np.uint8))
    run.demo(max_frames=3)                      # les autres séquences n'ont pas d'images : ignorées
    assert [c.name for c in sortie.iterdir()] == ["jour_MVI_20052.mp4"]
    assert service.video_info(sortie / "jour_MVI_20052.mp4")["images"] == 3
