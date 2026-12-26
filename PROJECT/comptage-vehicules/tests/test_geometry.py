from comptage.geometry import bottom_center, crossing_direction, distance_to_segment, point_in_polygon

A, B = (0, 100), (200, 100)     # ligne horizontale


def test_franchissement_vers_le_bas_et_vers_le_haut():
    bas = crossing_direction((50, 90), (50, 110), A, B)
    haut = crossing_direction((50, 110), (50, 90), A, B)
    assert bas != 0 and haut != 0
    assert bas == -haut         # sens opposés


def test_pas_de_franchissement():
    assert crossing_direction((50, 10), (60, 50), A, B) == 0      # reste au-dessus
    assert crossing_direction((50, 150), (60, 120), A, B) == 0    # reste en dessous


def test_on_coupe_la_droite_mais_pas_le_segment():
    # le déplacement traverse la droite y = 100, mais à x = 300, hors du segment [0, 200]
    assert crossing_direction((300, 90), (300, 110), A, B) == 0


def test_vehicule_immobile():
    assert crossing_direction((50, 100), (50, 100), A, B) == 0


def test_un_point_sur_la_ligne_ne_compte_qu_une_fois():
    # arrive pile sur la ligne, puis la dépasse : un seul franchissement sur les deux pas
    pas = [crossing_direction((50, 90), (50, 100), A, B),
           crossing_direction((50, 100), (50, 110), A, B)]
    assert sum(1 for p in pas if p != 0) == 1


def test_point_dans_polygone():
    carre = [(0, 0), (10, 0), (10, 10), (0, 10)]
    assert point_in_polygon((5, 5), carre)
    assert not point_in_polygon((15, 5), carre)


def test_distance_au_segment():
    assert distance_to_segment((100, 105), A, B) == 5
    assert distance_to_segment((210, 100), A, B) == 10      # au-delà de l'extrémité


def test_point_de_contact():
    assert bottom_center((10, 20, 30, 60)) == (20, 60)
