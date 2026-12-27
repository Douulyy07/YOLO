from comptage.data import (
    load_reference,
    parse_sequence_xml,
    reference_events,
    save_reference,
    split_sequences,
)

XML = """<sequence name="MVI_TEST">
  <sequence_attribute camera_state="stable" sence_weather="sunny"/>
  <ignored_region><box left="0" top="0" width="100" height="40"/></ignored_region>
  <frame density="2" num="1"><target_list>
    <target id="1"><box left="45" top="70" width="10" height="20"/>
      <attribute vehicle_type="car"/></target>
    <target id="2"><box left="145" top="70" width="10" height="20"/>
      <attribute vehicle_type="bus"/></target>
  </target_list></frame>
  <frame density="2" num="2"><target_list>
    <target id="1"><box left="45" top="95" width="10" height="20"/>
      <attribute vehicle_type="car"/></target>
    <target id="2"><box left="145" top="60" width="10" height="20"/>
      <attribute vehicle_type="bus"/></target>
  </target_list></frame>
</sequence>
"""
LIGNE = ((0, 100), (200, 100))


def test_lecture_du_xml(tmp_path):
    f = tmp_path / "MVI_TEST.xml"
    f.write_text(XML, encoding="utf-8")
    p = parse_sequence_xml(f)
    assert p["name"] == "MVI_TEST" and p["weather"] == "sunny"
    assert set(p["tracks"]) == {1, 2}
    assert p["tracks"][1][0][-1] == "car"
    assert p["ignored"] == [(0.0, 0.0, 100.0, 40.0)]


def test_comptage_de_reference(tmp_path):
    f = tmp_path / "MVI_TEST.xml"
    f.write_text(XML, encoding="utf-8")
    events = reference_events(parse_sequence_xml(f), LIGNE, fps=25)
    # le véhicule 1 (voiture) franchit la ligne y=100 entre l'image 1 (bas à 90) et 2 (bas à 115)
    assert len(events) == 1
    assert events[0]["type"] == "voiture" and events[0]["id"] == 1
    assert events[0]["t"] == 1 / 25      # image numéro 2


def test_sauvegarde_et_relecture(tmp_path):
    f = tmp_path / "MVI_TEST.xml"
    f.write_text(XML, encoding="utf-8")
    p = parse_sequence_xml(f)
    events = reference_events(p, LIGNE)
    save_reference(p, events, folder=tmp_path)
    assert load_reference("MVI_TEST", folder=tmp_path)["events"] == events


def test_decoupage_sans_melange_et_reproductible():
    noms = [f"MVI_{i}" for i in range(30)]
    reglage, test = split_sequences(noms, every=6, seed=1)
    assert len(reglage) == 5 and len(test) == 25
    assert not set(reglage) & set(test)
    assert sorted(reglage + test) == sorted(noms)
    assert split_sequences(noms, every=6, seed=1) == (reglage, test)


def test_decoupage_garde_au_moins_une_sequence_de_reglage():
    reglage, test = split_sequences(["a", "b", "c"], every=6)
    assert len(reglage) == 1 and len(test) == 2


def test_pick_sequences_une_sur_n_puis_limite():
    from comptage.data import pick_sequences
    noms = [f"MVI_{i}" for i in range(12)]
    assert pick_sequences(noms, every=4) == sorted(noms)[::4]
    assert pick_sequences(noms, every=4, max_seq=2) == sorted(noms)[::4][:2]
    assert pick_sequences(noms) == sorted(noms)


def test_une_sequence_peut_avoir_sa_propre_ligne():
    from comptage import config
    assert config.line_for("MVI_39051") == config.LINES["MVI_39051"]
    assert config.line_for("MVI_00000") == config.LINE   # séquence inconnue : ligne par défaut


def _voiture(debut_y, fin_y, x, haut, n=40):
    """Une trajectoire annotée qui descend en ligne droite, avec une boîte de hauteur `haut`."""
    pas = (fin_y - debut_y) / (n - 1)
    return [(i + 1, x - 15, debut_y + pas * i - haut, x + 15, debut_y + pas * i, "car") for i in range(n)]


def test_suggest_line_choisit_la_zone_ou_passent_les_vehicules_assez_gros():
    from comptage.data import suggest_line
    parsed = {"name": "MVI_x", "weather": "sunny", "ignored": [], "tracks": {
        1: _voiture(250, 520, 400, 60), 2: _voiture(250, 520, 450, 60), 3: _voiture(250, 520, 500, 60),
        4: _voiture(100, 200, 700, 15)}}      # un véhicule minuscule, tout en haut : à ignorer
    r = suggest_line(parsed, 960, 540)
    (x1, y), (x2, y2) = r["ligne"]
    assert y == y2 and 250 <= y <= 520
    assert x1 <= 400 and x2 >= 500 and x2 < 700
    assert r["vehicules"] == 3


def test_suggest_line_sans_vehicule_assez_gros_renvoie_none():
    from comptage.data import suggest_line
    parsed = {"name": "MVI_x", "weather": "sunny", "ignored": [], "tracks": {1: _voiture(250, 520, 400, 10)}}
    assert suggest_line(parsed, 960, 540) is None


def test_suggest_line_donne_un_comptage_de_reference():
    from comptage.data import reference_events, suggest_line
    parsed = {"name": "MVI_x", "weather": "sunny", "ignored": [], "tracks": {
        1: _voiture(250, 520, 400, 60), 2: _voiture(250, 520, 450, 60)}}
    ligne = suggest_line(parsed, 960, 540)["ligne"]
    assert len(reference_events(parsed, ligne)) == 2


def _lateral(x_debut, x_fin, y, n=40, haut=60):
    """Un véhicule qui roule de gauche à droite à hauteur constante."""
    pas = (x_fin - x_debut) / (n - 1)
    return [(i + 1, x_debut + pas * i - 15, y - haut, x_debut + pas * i + 15, y, "car") for i in range(n)]


def test_suggest_line_choisit_verticale_si_la_circulation_est_laterale():
    from comptage.data import reference_events, suggest_line
    parsed = {"name": "MVI_x", "weather": "sunny", "ignored": [], "tracks": {
        1: _lateral(100, 800, 300), 2: _lateral(100, 800, 330), 3: _lateral(100, 800, 360)}}
    r = suggest_line(parsed, 960, 540)
    (xa, ya), (xb, yb) = r["ligne"]
    assert r["orientation"] == "verticale" and xa == xb and ya < 300 and yb > 360
    assert len(reference_events(parsed, r["ligne"])) == 3
    assert suggest_line(parsed, 960, 540, orientation="horizontale") is None


def test_suggest_line_reste_horizontale_si_la_circulation_va_vers_la_camera():
    from comptage.data import suggest_line
    parsed = {"name": "MVI_x", "weather": "sunny", "ignored": [], "tracks": {
        1: _voiture(250, 520, 400, 60), 2: _voiture(250, 520, 450, 60)}}
    assert suggest_line(parsed, 960, 540)["orientation"] == "horizontale"