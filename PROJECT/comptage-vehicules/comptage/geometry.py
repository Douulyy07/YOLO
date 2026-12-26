"""Géométrie du comptage : franchissement d'une ligne, sens, zone d'intérêt."""
import math


def side(a, b, p) -> int:
    """De quel côté de la droite (a, b) se trouve p : -1 ou +1 (sur la droite compte comme +1)."""
    v = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    return -1 if v < 0 else 1


def crossing_direction(prev, cur, a, b) -> int:
    """Le déplacement prev -> cur franchit-il le segment [a, b] ?

    Renvoie 0 s'il n'y a pas de franchissement, sinon +1 ou -1 selon le sens
    (signe du produit vectoriel de (b - a) et (cur - prev)).
    """
    if side(a, b, prev) == side(a, b, cur):
        return 0          # même côté de la droite : pas de franchissement
    if side(prev, cur, a) == side(prev, cur, b):
        return 0          # on coupe la droite, mais à côté du segment [a, b]
    cross = (b[0] - a[0]) * (cur[1] - prev[1]) - (b[1] - a[1]) * (cur[0] - prev[0])
    return 1 if cross > 0 else -1


def point_in_polygon(p, polygon) -> bool:
    """Test du rayon : p est-il dans le polygone (liste de points) ?"""
    x, y = p
    inside = False
    n = len(polygon)
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            x_cross = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < x_cross:
                inside = not inside
    return inside


def distance_to_segment(p, a, b) -> float:
    """Distance du point p au segment [a, b]."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    longueur2 = dx * dx + dy * dy
    if longueur2 == 0:
        return math.dist(p, a)
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / longueur2
    t = max(0.0, min(1.0, t))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def bottom_center(box):
    """Point de contact avec la route : milieu du bord bas de la boîte (x1, y1, x2, y2)."""
    return ((box[0] + box[2]) / 2, box[3])
