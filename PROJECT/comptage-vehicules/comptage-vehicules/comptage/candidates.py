"""Les versions à comparer, de la plus simple à la plus complète (voir section 5 de l'étude)."""
from dataclasses import dataclass

from comptage import config


@dataclass(frozen=True)
class Candidate:
    name: str
    kind: str            # "fond" (soustraction d'arrière-plan) ou "yolo"
    use_tracker: bool    # suivi ByteTrack ou non
    use_roi: bool        # zone d'intérêt ou non
    conf: float          # seuil de confiance
    iou: float
    vote: bool = False   # type = catégorie majoritaire sur la trajectoire
    model: str = None    # poids YOLO à utiliser (None : le modèle par défaut)


def candidates() -> dict:
    """Renvoie {nom: Candidate}. Le PREMIER est la baseline la plus simple."""
    c = {
        "C0_fond": Candidate("C0_fond", "fond", False, False, 0.0, 0.0),
        "C1_yolo_sans_suivi": Candidate("C1_yolo_sans_suivi", "yolo", False, False, 0.25, 0.7,
                                        model=config.BASE_MODEL),
        "C2_yolo_bytetrack": Candidate("C2_yolo_bytetrack", "yolo", True, False, 0.25, 0.7,
                                       model=config.BASE_MODEL),
        "C3_yolo_bytetrack_regle": Candidate("C3_yolo_bytetrack_regle", "yolo", True, True,
                                             config.CONF, config.IOU, vote=True, model=config.BASE_MODEL),
    }
    if config.FINETUNED.exists():     # C4 : comme C3, avec le modèle fine-tuné
        c["C4_yolo_finetune"] = Candidate("C4_yolo_finetune", "yolo", True, True, config.CONF,
                                          config.IOU, vote=True, model=str(config.FINETUNED))
    return c
