"""Fait tourner un candidat sur une séquence et renvoie la liste des passages détectés."""
from comptage import config
from comptage.counting import BandCounter, LineCounter


def list_images(seq):
    return sorted((config.IMAGES_DIR / seq).glob("img*.jpg"))


def _run_fond(images, line):
    """C0 : soustraction d'arrière-plan (OpenCV), on compte les objets mobiles près de la ligne."""
    import cv2

    sub = cv2.createBackgroundSubtractorMOG2(history=200, varThreshold=25, detectShadows=True)
    noyau = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    counter = BandCounter(line[0], line[1])
    for i, path in enumerate(images):
        img = cv2.imread(str(path))
        masque = sub.apply(img)
        if i % config.FRAME_STRIDE:
            continue
        masque = cv2.morphologyEx((masque == 255).astype("uint8") * 255, cv2.MORPH_OPEN, noyau)
        contours, _ = cv2.findContours(masque, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in contours:
            if cv2.contourArea(c) < config.MIN_AREA:
                continue
            x, y, w, h = cv2.boundingRect(c)
            counter.update(i / config.FPS, "inconnu", (x, y, x + w, y + h))
    return counter.events


def _run_yolo(cand, images, line, roi):
    from comptage.detect import iter_detections

    if cand.use_tracker:
        counter = LineCounter(line[0], line[1], roi if cand.use_roi else None, cand.vote)
    else:
        counter = BandCounter(line[0], line[1])
    for num, dets in iter_detections(images, cand.use_tracker, cand.conf, cand.iou,
                                    model_name=cand.model):
        t = (num - 1) / config.FPS
        for tid, groupe, box in dets:
            if cand.use_tracker:
                if tid is not None:
                    counter.update(t, tid, groupe, box)
            else:
                counter.update(t, groupe, box)
    return counter.events


def run_candidate(cand, seq, line=None, roi=None):
    line = line or config.line_for(seq)
    roi = roi if roi is not None else config.ROI
    images = list_images(seq)
    if not images:
        raise FileNotFoundError(f"Aucune image trouvée pour {seq} dans {config.IMAGES_DIR / seq}")
    if cand.kind == "fond":
        return _run_fond(images, line)
    return _run_yolo(cand, images, line, roi)