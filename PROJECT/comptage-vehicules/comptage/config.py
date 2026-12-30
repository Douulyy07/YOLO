"""Réglages du projet. Tout ce qui change d'une expérience à l'autre est ici."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Données UA-DETRAC (à télécharger à la main, voir README)
DATA_DIR = ROOT / "data" / "ua-detrac"
IMAGES_DIR = DATA_DIR / "images"       # images/MVI_20011/img00001.jpg ...
ANNOS_DIR = DATA_DIR / "annotations"   # annotations/MVI_20011.xml
REF_DIR = ROOT / "data" / "reference"  # comptages de référence (créés par "prepare")
RESULTS_DIR = ROOT / "results"         # metrics.json

SEED = 42
FPS = 25               # images par seconde des séquences
FRAME_STRIDE = 1       # 2 = on ne traite qu'une image sur deux
# Vidéo en direct dans l'interface : on montre une image traitée sur N (le comptage, lui, les utilise toutes).
# 1 = toutes les images (plus lent à afficher), 3 = environ 6 images par seconde. Variable COMPTAGE_AFFICHAGE.
AFFICHAGE_UN_SUR = max(1, int(os.environ.get("COMPTAGE_AFFICHAGE", "3")))

# Modèle YOLO pré-entraîné (utilisé par les candidats C1, C2 et C3 : on les compare toujours avec lui)
BASE_MODEL = "yolo26n.pt"   # repli si besoin : "yolo11n.pt"
# Modèle après fine-tuning (candidat C4)
FINETUNED = ROOT / "models" / "comptage-yolo.pt"


def default_model() -> str:
    """Modèle utilisé par l'application : COMPTAGE_MODEL si elle est définie, sinon le modèle
    fine-tuné s'il est présent, sinon le modèle pré-entraîné."""
    voulu = os.environ.get("COMPTAGE_MODEL")
    if voulu:
        return voulu
    return str(FINETUNED) if FINETUNED.exists() else BASE_MODEL


MODEL = default_model()
TRACKER = "bytetrack.yaml"
CONF = 0.35            # seuil réglé (candidat C3). Les baselines gardent le seuil par défaut
IOU = 0.5

# Classes COCO utilisées -> catégorie du projet
COCO_CLASSES = {2: "voiture", 3: "moto", 5: "bus", 7: "poids_lourd"}
# Types annotés dans UA-DETRAC -> catégorie du projet
DETRAC_TYPES = {"car": "voiture", "van": "voiture", "bus": "bus", "others": "poids_lourd"}

# Ligne de comptage (deux points, en pixels) et zone d'intérêt (polygone ou None).
# À régler sur une séquence de réglage, en regardant une image.
LINE = ((330, 300), (960, 300))
# Certaines séquences ont une autre caméra : leur ligne est réglée à part (en regardant une image).
LINES = {
    "MVI_39051": ((540, 440), (810, 440)),
    "MVI_39311": ((220, 410), (780, 410)),
    "MVI_39371": ((60, 430), (630, 430)),
    "MVI_39501": ((360, 390), (880, 390)),
}

# Lignes proposées par la commande "ligne" (puis enregistrées avec --ecrire) : lignes.json
LIGNES_JSON = Path(os.environ.get("COMPTAGE_LIGNES", ROOT / "lignes.json"))
if LIGNES_JSON.exists():
    for _nom, (_a, _b) in json.loads(LIGNES_JSON.read_text(encoding="utf-8")).items():
        LINES[_nom] = (tuple(_a), tuple(_b))

# pour proposer une ligne, on ne regarde que les véhicules au moins aussi hauts (en pixels)
LINE_MIN_BOX_HEIGHT = 35


def line_for(seq):
    """Ligne de comptage d'une séquence : la sienne si elle en a une, sinon LINE."""
    return LINES.get(seq, LINE)


# Vidéos de démonstration proposées dans l'interface (fichiers sur le PC, jamais sur GitHub)
DEMO_DIR = Path(os.environ.get("COMPTAGE_VIDEOS_DEMO", ROOT / "videos-demo"))
TAILLE_UA_DETRAC = (960, 540)   # les lignes de LINES sont données en pixels sur des images de cette taille

# Pour une vidéo envoyée à l'API (taille inconnue) : la ligne est donnée en fractions de l'image.
# (0.34, 0.56) -> (1.0, 0.56) correspond à peu près à notre LINE sur une image de 960 x 540.
LINE_REL = ((0.34, 0.56), (1.0, 0.56))

ROI = None             # exemple : [(0, 200), (960, 200), (960, 540), (0, 540)]
BAND = 6               # largeur de la bande (pixels) pour les baselines sans suivi
MIN_AREA = 400         # surface minimale d'un objet en mouvement (baseline C0)

# Évaluation
TOLERANCE_S = 1.0      # tolérance pour associer un passage détecté à un passage réel
SPLIT_EVERY = 6        # une séquence sur six sert au réglage, les autres au test
DAY_WEATHER = ("cloudy", "sunny")   # conditions sur lesquelles portent les critères
MIN_PASSAGES_POURCENT = 10   # sous ce nombre de passages réels, un pourcentage ne veut rien dire
MAIN_METRIC = "erreur_totale"       # plus petit = meilleur
