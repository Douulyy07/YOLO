"""Lecture des annotations UA-DETRAC, comptage de référence et découpage des séquences.

Attention : le format XML ci-dessous est reconstitué de mémoire (une balise <frame> par image,
avec des <target id=...> qui contiennent <box left top width height> et <attribute vehicle_type>).
À vérifier sur un vrai fichier de DETRAC-Annos avant de lancer sur tout le jeu.
"""
import json
import random
import xml.etree.ElementTree as ET
from pathlib import Path

from comptage import config
from comptage.counting import LineCounter
from comptage.geometry import bottom_center


def parse_sequence_xml(path) -> dict:
    """Lit un fichier d'annotations et renvoie {name, weather, tracks, ignored}.

    - tracks : {id: [(frame, x1, y1, x2, y2, type), ...]} trié par image
    - ignored : liste de rectangles (x1, y1, x2, y2) exclus des annotations
    """
    root = ET.parse(path).getroot()
    attr = root.find("sequence_attribute")
    weather = None
    if attr is not None:
        weather = attr.get("sence_weather") or attr.get("scene_weather")

    tracks = {}
    for frame in root.iter("frame"):
        num = int(frame.get("num"))
        for target in frame.iter("target"):
            box = target.find("box")
            att = target.find("attribute")
            left, top = float(box.get("left")), float(box.get("top"))
            width, height = float(box.get("width")), float(box.get("height"))
            vtype = att.get("vehicle_type") if att is not None else "others"
            tracks.setdefault(int(target.get("id")), []).append(
                (num, left, top, left + width, top + height, vtype))
    for obs in tracks.values():
        obs.sort()

    ignored = []
    for box in root.findall("ignored_region/box"):
        left, top = float(box.get("left")), float(box.get("top"))
        ignored.append((left, top, left + float(box.get("width")), top + float(box.get("height"))))

    return {"name": root.get("name") or Path(path).stem, "weather": weather,
            "tracks": tracks, "ignored": ignored}


def _in_ignored(p, ignored) -> bool:
    return any(x1 <= p[0] <= x2 and y1 <= p[1] <= y2 for x1, y1, x2, y2 in ignored)


def reference_events(parsed, line=None, roi=None, fps=None) -> list:
    """Comptage de référence : on applique notre ligne aux trajectoires annotées."""
    line = line or config.line_for(parsed["name"])
    fps = fps or config.FPS
    counter = LineCounter(line[0], line[1], roi)
    mouvements = []
    for tid, obs in parsed["tracks"].items():
        for num, x1, y1, x2, y2, vtype in obs:
            if _in_ignored(bottom_center((x1, y1, x2, y2)), parsed["ignored"]):
                continue
            mouvements.append((num, tid, vtype, (x1, y1, x2, y2)))
    for num, tid, vtype, box in sorted(mouvements, key=lambda m: (m[0], m[1])):
        groupe = config.DETRAC_TYPES.get(vtype, "poids_lourd")
        counter.update((num - 1) / fps, tid, groupe, box)
    return counter.events


def _percentile(valeurs, p):
    valeurs = sorted(valeurs)
    return valeurs[min(len(valeurs) - 1, int(p / 100 * len(valeurs)))]


def _suggest_axis(parsed, largeur, hauteur, min_h, verticale):
    """Cherche la meilleure ligne droite, horizontale ou verticale, d'après les trajectoires annotées."""
    n_pos, n_autre = (largeur, hauteur) if verticale else (hauteur, largeur)
    positions = list(range(int(0.05 * n_pos if verticale else 0.30 * n_pos), int(0.95 * n_pos), 10))
    # position -> {id du véhicule: (coordonnée sur l'autre axe, hauteur de la boîte)}
    passages = {p: {} for p in positions}
    for tid, obs in parsed["tracks"].items():
        pts = []
        for _, x1, y1, x2, y2, _ in obs:
            c = bottom_center((x1, y1, x2, y2))
            if not _in_ignored(c, parsed["ignored"]):
                pts.append((c[0], c[1], y2 - y1) if verticale else (c[1], c[0], y2 - y1))
        for (pa, oa, ha), (pb, ob, hb) in zip(pts, pts[1:]):
            if pa == pb:
                continue
            for pos in positions:
                if min(pa, pb) <= pos < max(pa, pb) and tid not in passages[pos]:
                    t = (pos - pa) / (pb - pa)
                    if ha + t * (hb - ha) >= min_h:
                        passages[pos][tid] = (oa + t * (ob - oa), ha + t * (hb - ha))
    meilleur = max((len(v) for v in passages.values()), default=0)
    if meilleur == 0:
        return None
    plateau = [p for p in positions if len(passages[p]) >= 0.9 * meilleur]
    pos = plateau[len(plateau) // 2]
    autres = [o for o, _ in passages[pos].values()]
    o1 = max(0.0, _percentile(autres, 2) - 20)
    o2 = min(float(n_autre), _percentile(autres, 98) + 20)
    if o2 - o1 < 0.15 * n_autre:                 # trop courte : on l'élargit autour du centre
        centre = (o1 + o2) / 2
        o1, o2 = max(0.0, centre - 0.075 * n_autre), min(float(n_autre), centre + 0.075 * n_autre)
    hs = sorted(h for _, h in passages[pos].values())
    ligne = ((pos, round(o1)), (pos, round(o2))) if verticale else ((round(o1), pos), (round(o2), pos))
    nom = "verticale" if verticale else "horizontale"
    return {"ligne": ligne, "vehicules": len(passages[pos]), "orientation": nom,
            "hauteur_boite_mediane": round(hs[len(hs) // 2])}


def suggest_line(parsed, largeur, hauteur, min_hauteur_boite=None, orientation="auto"):
    """Propose une ligne à partir des trajectoires annotées (jamais des résultats de YOLO).

    On cherche l'endroit de l'image où passent le plus de véhicules annotés, en ne gardant que ceux
    qui sont assez gros à cet endroit (sinon YOLO ne les verrait pas). `orientation` : "horizontale",
    "verticale" ou "auto" (on prend la verticale seulement si elle donne nettement plus de passages,
    c'est-à-dire quand la circulation va surtout de gauche à droite). Renvoie None si rien ne convient.
    """
    min_h = min_hauteur_boite or config.LINE_MIN_BOX_HEIGHT
    horiz = None if orientation == "verticale" else _suggest_axis(parsed, largeur, hauteur, min_h, False)
    vert = None if orientation == "horizontale" else _suggest_axis(parsed, largeur, hauteur, min_h, True)
    if horiz is None:
        return vert
    if vert is not None and orientation == "auto" and vert["vehicules"] >= 1.3 * horiz["vehicules"]:
        return vert
    return horiz


def split_sequences(names, every=None, seed=None):
    """Sépare les séquences : environ une sur `every` pour le réglage, le reste pour le test."""
    every = every or config.SPLIT_EVERY
    seed = config.SEED if seed is None else seed
    names = sorted(names)
    mélange = names[:]
    random.Random(seed).shuffle(mélange)
    n_reglage = max(1, len(names) // every)
    return sorted(mélange[:n_reglage]), sorted(mélange[n_reglage:])


def pick_sequences(test, every=None, max_seq=None):
    """Choisit les séquences à évaluer : une sur `every` (pour mélanger jour, nuit, pluie),
    puis au plus `max_seq` d'entre elles."""
    test = sorted(test)
    if every:
        test = test[::every]
    if max_seq:
        test = test[:max_seq]
    return test


def save_reference(parsed, events, folder=None) -> Path:
    folder = Path(folder or config.REF_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f'{parsed["name"]}.json'
    out.write_text(json.dumps({"name": parsed["name"], "weather": parsed["weather"],
                               "events": events}, indent=2), encoding="utf-8")
    return out


def load_reference(name, folder=None) -> dict:
    folder = Path(folder or config.REF_DIR)
    return json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))