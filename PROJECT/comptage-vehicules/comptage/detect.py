"""Détection et suivi avec YOLO (Ultralytics). Non testé dans les tests automatiques : il faut le modèle."""
from comptage import config


def _detections(res):
    """Résultat Ultralytics d'une image -> [(id ou None, catégorie, (x1, y1, x2, y2)), ...]."""
    boxes = res.boxes
    ids = boxes.id.int().tolist() if boxes.id is not None else [None] * len(boxes)
    return [(tid, config.COCO_CLASSES[cls], tuple(xyxy))
            for tid, cls, xyxy in zip(ids, boxes.cls.int().tolist(), boxes.xyxy.tolist())]


def iter_video_detections(video_path, conf, iou, stride=None, model_name=None):
    """Comme iter_detections, mais sur un fichier vidéo : YOLO + ByteTrack image par image.

    Un nouveau modèle est chargé à chaque vidéo, pour que le suivi reparte de zéro.
    """
    import cv2
    from ultralytics import YOLO

    model = YOLO(model_name or config.MODEL)
    stride = stride or config.FRAME_STRIDE
    classes = list(config.COCO_CLASSES)
    cap = cv2.VideoCapture(str(video_path))
    try:
        i = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if i % stride == 0:
                res = model.track(frame, persist=True, tracker=config.TRACKER, conf=conf,
                                  iou=iou, classes=classes, verbose=False)[0]
                yield i + 1, _detections(res)
            i += 1
    finally:
        cap.release()


def iter_detections(image_paths, use_tracker, conf, iou, stride=None, model_name=None):
    """Passe les images dans YOLO et renvoie, pour chaque image traitée,
    (numéro d'image, [(id ou None, catégorie, (x1, y1, x2, y2)), ...]).

    Les numéros d'image commencent à 1 comme dans UA-DETRAC.
    """
    from ultralytics import YOLO  # import ici : le reste du projet marche sans ultralytics

    model = YOLO(model_name or config.MODEL)
    stride = stride or config.FRAME_STRIDE
    classes = list(config.COCO_CLASSES)
    for i, path in enumerate(image_paths):
        if i % stride:
            continue
        if use_tracker:
            res = model.track(str(path), persist=True, tracker=config.TRACKER, conf=conf,
                              iou=iou, classes=classes, verbose=False)[0]
        else:
            res = model.predict(str(path), conf=conf, iou=iou, classes=classes, verbose=False)[0]
        yield i + 1, _detections(res)
