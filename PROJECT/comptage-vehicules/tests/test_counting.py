from comptage.counting import BandCounter, LineCounter, totals

A, B = (0, 100), (200, 100)


def box_en(x, y):
    """Petite boîte dont le point bas est en (x, y)."""
    return (x - 5, y - 10, x + 5, y)


def test_un_vehicule_est_compte_une_seule_fois():
    c = LineCounter(A, B)
    for t, y in enumerate([80, 90, 105, 120]):
        c.update(t, 1, "voiture", box_en(50, y))
    assert len(c.events) == 1


def test_aller_retour_ne_recompte_pas():
    c = LineCounter(A, B)
    for t, y in enumerate([90, 110, 90, 110]):
        c.update(t, 1, "voiture", box_en(50, y))
    assert len(c.events) == 1


def test_deux_vehicules_en_sens_oppose():
    c = LineCounter(A, B)
    for t in range(2):
        c.update(t, 1, "voiture", box_en(50, 90 + 20 * t))     # descend
        c.update(t, 2, "bus", box_en(150, 110 - 20 * t))       # monte
    assert len(c.events) == 2
    assert c.events[0]["sens"] == -c.events[1]["sens"]
    assert {e["type"] for e in c.events} == {"voiture", "bus"}


def test_hors_zone_d_interet_on_ignore():
    roi = [(0, 0), (200, 0), (200, 95), (0, 95)]     # s'arrête avant la ligne
    c = LineCounter(A, B, roi)
    for t, y in enumerate([80, 90, 105, 120]):
        c.update(t, 1, "voiture", box_en(50, y))
    assert c.events == []


def test_un_vehicule_vu_une_seule_fois_n_est_pas_compte():
    c = LineCounter(A, B)
    assert c.update(0, 1, "voiture", box_en(50, 120)) is None


def test_baseline_sans_suivi_compte_les_doublons():
    c = BandCounter(A, B, band=6)
    for t in range(3):                     # le même véhicule reste 3 images près de la ligne
        c.update(t, "voiture", box_en(50, 100 + t))
    assert len(c.events) == 3              # trois « passages » : c'est le défaut de cette baseline


def test_totaux():
    events = [{"t": 0, "id": 1, "type": "voiture", "sens": 1},
              {"t": 1, "id": 2, "type": "voiture", "sens": -1},
              {"t": 2, "id": 3, "type": "bus", "sens": 1}]
    tot = totals(events)
    assert tot["total"] == 3
    assert tot["par_type"] == {"voiture": 2, "bus": 1}


def _passage_avec_changement_de_type(vote):
    """Un véhicule vu 'voiture' sur 4 images, puis 'bus' juste à l'image où il franchit la ligne."""
    c = LineCounter((0, 100), (200, 100), vote=vote)
    for y, groupe in [(60, "voiture"), (70, "voiture"), (80, "voiture"), (90, "voiture"),
                      (110, "bus")]:
        c.update(y / 10, 1, groupe, (90, y - 20, 110, y))
    return c.events


def test_sans_vote_le_type_est_celui_de_l_image_du_passage():
    assert [e["type"] for e in _passage_avec_changement_de_type(False)] == ["bus"]


def test_avec_vote_le_type_est_le_plus_frequent_sur_la_trajectoire():
    assert [e["type"] for e in _passage_avec_changement_de_type(True)] == ["voiture"]
