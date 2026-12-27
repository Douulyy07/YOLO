"""Prépare les données pour le fine-tuning de YOLO (candidat C4).

On n'utilise que les séquences de réglage : les séquences de test ne sont jamais vues à l'entraînement.
Les classes gardent les numéros COCO (voiture = 2, bus = 5, poids lourd = 7), donc le reste du projet
n'a rien à changer.
"""
import shutil
from pathlib import Path

from comptage import config
from comptage.data import parse_sequence_xml, split_sequences

COCO_NAMES = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat", "traffic light",
    "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat", "dog", "horse", "sheep", "cow",
    "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella", "handbag", "tie", "suitcase", "skis",
    "snowboard", "sports ball", "kite", "baseball bat", "baseball glove", "skateboard", "surfboard",
    "tennis racket", "bottle", "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple",
    "sandwich", "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch",
    "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse", "remote", "keyboard",
    "cell phone", "microwave", "oven", "toaster", "sink", "refrigerator", "book", "clock", "vase",
    "scissors", "teddy bear", "hair drier", "toothbrush",
]
GRIS = (114, 114, 114)   # couleur utilisée pour cacher les zones ignorées par les annotations

CLASSE_COCO = {categorie: num for num, categorie in config.COCO_CLASSES.items()}


def lignes_yolo(boites, largeur, hauteur) -> list:
    """[(x1, y1, x2, y2, type)] -> lignes « classe cx cy l h » (valeurs entre 0 et 1)."""
    lignes = []
    for x1, y1, x2, y2, vtype in boites:
        x1, x2 = max(0.0, x1), min(float(largeur), x2)
        y1, y2 = max(0.0, y1), min(float(hauteur), y2)
        if x2 - x1 < 2 or y2 - y1 < 2:
            continue
        categorie = config.DETRAC_TYPES.get(vtype, "poids_lourd")
        lignes.append(f"{CLASSE_COCO[categorie]} {(x1 + x2) / 2 / largeur:.6f} {(y1 + y2) / 2 / hauteur:.6f} "
                      f"{(x2 - x1) / largeur:.6f} {(y2 - y1) / hauteur:.6f}")
    return lignes


def sequences_de_reglage() -> list:
    noms = sorted(p.stem for p in config.ANNOS_DIR.glob("*.xml") if (config.IMAGES_DIR / p.stem).is_dir())
    if not noms:
        raise SystemExit("Aucune séquence trouvée : vérifiez les dossiers images et annotations.")
    return split_sequences(noms)[0]


def export_dataset(sortie=None, stride=5, val_every=4) -> dict:
    """Écrit un jeu de données au format YOLO (images + labels + data.yaml) et un fichier zip."""
    import cv2

    sortie = Path(sortie or config.RESULTS_DIR / "yolo_dataset")
    if sortie.exists():
        shutil.rmtree(sortie)
    seqs = sequences_de_reglage()
    val = seqs[val_every - 1::val_every] or seqs[-1:]
    compte = {"train": 0, "val": 0}
    for seq in seqs:
        sous = "val" if seq in val else "train"
        (sortie / "images" / sous).mkdir(parents=True, exist_ok=True)
        (sortie / "labels" / sous).mkdir(parents=True, exist_ok=True)
        parsed = parse_sequence_xml(config.ANNOS_DIR / f"{seq}.xml")
        par_image = {}
        for obs in parsed["tracks"].values():
            for num, x1, y1, x2, y2, vtype in obs:
                par_image.setdefault(num, []).append((x1, y1, x2, y2, vtype))
        images = sorted((config.IMAGES_DIR / seq).glob("img*.jpg"))
        for i, chemin in enumerate(images):
            if i % stride:
                continue
            img = cv2.imread(str(chemin))
            hauteur, largeur = img.shape[:2]
            for x1, y1, x2, y2 in parsed["ignored"]:
                cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)), GRIS, -1)
            nom = f"{seq}_{chemin.stem}"
            cv2.imwrite(str(sortie / "images" / sous / f"{nom}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
            lignes = lignes_yolo(par_image.get(i + 1, []), largeur, hauteur)
            (sortie / "labels" / sous / f"{nom}.txt").write_text("\n".join(lignes), encoding="utf-8")
            compte[sous] += 1
        print(f"{seq} ({parsed['weather']}) -> {sous}")
    noms = "\n".join(f"  {i}: {n}" for i, n in enumerate(COCO_NAMES))
    yaml = f"path: /content/yolo_dataset\ntrain: images/train\nval: images/val\nnames:\n{noms}\n"
    (sortie / "data.yaml").write_text(yaml, encoding="utf-8")
    archive = shutil.make_archive(str(sortie), "zip", sortie)
    return {"sequences": seqs, "validation": val, "images": compte, "zip": archive}