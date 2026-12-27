import cv2
import numpy as np

from comptage import config
from comptage.finetune import export_dataset, lignes_yolo, sequences_de_reglage


def test_lignes_yolo_donne_des_valeurs_normalisees_et_les_classes_coco():
    lignes = lignes_yolo([(100, 100, 300, 200, "car"), (0, 0, 960, 540, "bus"), (10, 10, 11, 11, "car")],
                         960, 540)
    assert len(lignes) == 2                      # la boîte de 1 pixel est ignorée
    classe, cx, cy, w, h = lignes[0].split()
    assert classe == "2" and float(cx) == round(200 / 960, 6) and float(h) == round(100 / 540, 6)
    assert lignes[1].startswith("5 0.500000 0.500000 1.000000 1.000000")


def test_lignes_yolo_decoupe_ce_qui_depasse_de_l_image():
    (ligne,) = lignes_yolo([(900, 500, 1100, 700, "others")], 960, 540)
    classe, cx, cy, w, h = ligne.split()
    assert classe == "7" and float(w) == round(60 / 960, 6) and float(h) == round(40 / 540, 6)


def _fausses_donnees(tmp_path, monkeypatch, n=12):
    images, annos = tmp_path / "images", tmp_path / "annotations"
    for k in range(n):
        seq = f"MVI_{1000 + k}"
        (images / seq).mkdir(parents=True)
        (annos).mkdir(exist_ok=True)
        cadres = ""
        for i in range(1, 11):
            cv2.imwrite(str(images / seq / f"img{i:05d}.jpg"), np.full((100, 200, 3), 200, np.uint8))
            cadres += (f'<frame num="{i}"><target_list><target id="1"><box left="20" top="20" width="40" '
                       f'height="30"/><attribute vehicle_type="car"/></target></target_list></frame>')
        (annos / f"{seq}.xml").write_text(
            f'<sequence name="{seq}"><sequence_attribute sence_weather="sunny"/>'
            f'<ignored_region><box left="150" top="0" width="50" height="50"/></ignored_region>'
            f'{cadres}</sequence>', encoding="utf-8")
    monkeypatch.setattr(config, "IMAGES_DIR", images)
    monkeypatch.setattr(config, "ANNOS_DIR", annos)


def test_l_export_n_utilise_que_les_sequences_de_reglage(tmp_path, monkeypatch):
    _fausses_donnees(tmp_path, monkeypatch)
    reglage = sequences_de_reglage()
    assert 1 <= len(reglage) < 12
    r = export_dataset(tmp_path / "sortie", stride=5, val_every=4)
    exportees = {f.name.rsplit("_img", 1)[0] for f in (tmp_path / "sortie" / "images").rglob("*.jpg")}
    assert exportees == set(reglage)             # aucune séquence de test n'est exportée
    assert r["images"]["train"] + r["images"]["val"] == 2 * len(reglage)   # images 1 et 6 de chaque séquence
    assert set(r["validation"]) <= set(reglage) and r["validation"]
    assert (tmp_path / "sortie" / "data.yaml").exists() and r["zip"].endswith(".zip")


def test_l_export_cache_les_zones_ignorees_et_ecrit_les_labels(tmp_path, monkeypatch):
    _fausses_donnees(tmp_path, monkeypatch)
    export_dataset(tmp_path / "sortie", stride=5)
    image = next((tmp_path / "sortie" / "images").rglob("*.jpg"))
    pixel = cv2.imread(str(image))[10, 170]      # dans la zone ignorée
    assert tuple(int(v) for v in pixel) != (200, 200, 200)
    label = next((tmp_path / "sortie" / "labels").rglob("*.txt")).read_text().split()
    assert label[0] == "2"


def test_ligne_toutes_ecrit_une_ligne_par_sequence(tmp_path, monkeypatch):
    import json

    from comptage import run
    images, annos = tmp_path / "images", tmp_path / "annotations"
    annos.mkdir()
    for k in range(3):
        seq = f"MVI_{2000 + k}"
        (images / seq).mkdir(parents=True)
        cadres = ""
        for i in range(10):
            cv2.imwrite(str(images / seq / f"img{i + 1:05d}.jpg"), np.full((100, 200, 3), 100, np.uint8))
            cadres += (f'<frame num="{i + 1}"><target_list><target id="1">'
                       f'<box left="{10 + 15 * i}" top="50" width="20" height="40"/>'
                       f'<attribute vehicle_type="car"/></target></target_list></frame>')
        (annos / f"{seq}.xml").write_text(
            f'<sequence name="{seq}"><sequence_attribute sence_weather="sunny"/>{cadres}</sequence>',
            encoding="utf-8")
    monkeypatch.setattr(config, "IMAGES_DIR", images)
    monkeypatch.setattr(config, "ANNOS_DIR", annos)
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(config, "LIGNES_JSON", tmp_path / "lignes.json")
    run.ligne(["toutes"], ecrire=True)
    ecrites = json.loads((tmp_path / "lignes.json").read_text(encoding="utf-8"))
    assert sorted(ecrites) == ["MVI_2000", "MVI_2001", "MVI_2002"]
    (xa, ya), (xb, yb) = ecrites["MVI_2000"]
    assert xa == xb and ya < yb              # ligne verticale : les véhicules vont de gauche à droite