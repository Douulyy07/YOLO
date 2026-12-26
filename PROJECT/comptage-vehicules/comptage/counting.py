"""Compteurs de véhicules."""
from collections import Counter, defaultdict

from comptage import config
from comptage.geometry import bottom_center, crossing_direction, distance_to_segment, point_in_polygon


class LineCounter:
    """Compte les véhicules suivis qui franchissent la ligne [a, b].

    Un identifiant n'est compté qu'une fois (anti-doublon). Les positions hors de la
    zone d'intérêt `roi` sont ignorées. Avec `vote=True`, le type d'un véhicule est la
    catégorie la plus fréquente sur toute sa trajectoire, et pas celle de l'image où il
    franchit la ligne (YOLO change parfois de catégorie d'une image à l'autre).
    """

    def __init__(self, a, b, roi=None, vote=False):
        self.a, self.b, self.roi, self.vote = a, b, roi, vote
        self.votes = defaultdict(Counter)   # id -> nombre de fois vu par catégorie
        self.last = {}          # id -> dernière position
        self.counted = set()    # ids déjà comptés
        self.events = []        # un dict par passage : t, id, type, sens

    def update(self, t, track_id, group, box):
        """Met à jour avec une détection suivie. Renvoie le passage s'il y en a un, sinon None."""
        p = bottom_center(box)
        if self.roi is not None and not point_in_polygon(p, self.roi):
            self.last.pop(track_id, None)
            return None
        self.votes[track_id][group] += 1
        prev = self.last.get(track_id)
        self.last[track_id] = p
        if prev is None or track_id in self.counted:
            return None
        sens = crossing_direction(prev, p, self.a, self.b)
        if sens == 0:
            return None
        self.counted.add(track_id)
        if self.vote:
            group = self.votes[track_id].most_common(1)[0][0]
        event = {"t": t, "id": track_id, "type": group, "sens": sens}
        self.events.append(event)
        return event


class BandCounter:
    """Baseline sans suivi : on compte chaque détection proche de la ligne, image par image.

    Un même véhicule est donc compté plusieurs fois (doublons) : c'est voulu, ça montre
    pourquoi le suivi est nécessaire. Le sens n'est pas connu (sens = 0).
    """

    def __init__(self, a, b, band=config.BAND):
        self.a, self.b, self.band = a, b, band
        self.events = []

    def update(self, t, group, box):
        if distance_to_segment(bottom_center(box), self.a, self.b) <= self.band:
            self.events.append({"t": t, "id": None, "type": group, "sens": 0})


def totals(events) -> dict:
    """Totaux d'une liste de passages : au total, par type, et par type et sens."""
    par_type = defaultdict(int)
    par_type_sens = defaultdict(int)
    for e in events:
        par_type[e["type"]] += 1
        par_type_sens[f'{e["type"]}|{e["sens"]}'] += 1
    return {"total": len(events), "par_type": dict(par_type), "par_type_sens": dict(par_type_sens)}
