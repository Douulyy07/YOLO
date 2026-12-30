"""Interface Streamlit : envoyer une vidéo, voir les passages comptés, surveiller le service.

Lancer : python -m streamlit run ui/app.py   (l'API doit tourner, voir le README)
"""
import tempfile
from pathlib import Path

import cv2
import pandas as pd
import streamlit as st

from comptage import config, service
from comptage.client import ClientApi, ErreurApi
from comptage.service import premiere_image

st.set_page_config(page_title="Comptage de véhicules", page_icon="🚗", layout="wide")
client = ClientApi()

LARGEUR_ANALYSE = 480    # largeur des images envoyées par l'API (voir service._en_jpeg) :
                         # la première image est réduite pareil, donc les deux ont la même taille
TYPES = (("voiture", "Voitures"), ("bus", "Bus"), ("poids_lourd", "Poids lourds"), ("moto", "Motos"))

st.markdown(
    """<style>
    .block-container {padding-top: 2rem; max-width: 1250px;}
    [data-testid="stImage"] img {width: 100% !important; height: auto;}
    [data-testid="stMetric"] {background: rgba(128,128,128,0.10); border-radius: 10px; padding: 10px 14px;}
    </style>""",
    unsafe_allow_html=True)


def dessiner_ligne(image, ligne_y, x_min, x_max):
    """Première image réduite à la taille des images de la vidéo en direct, avec la ligne de comptage."""
    h, w = image.shape[:2]
    sortie = image.copy()
    cv2.line(sortie, (int(x_min * w), int(ligne_y * h)), (int(x_max * w), int(ligne_y * h)),
             (255, 255, 255), 3)
    if w > LARGEUR_ANALYSE:
        sortie = cv2.resize(sortie, (LARGEUR_ANALYSE, int(h * LARGEUR_ANALYSE / w)),
                            interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(sortie, cv2.COLOR_BGR2RGB)


def libelle_demo(chemin):
    """nuit_difficile_MVI_40991.mp4 -> « nuit difficile (MVI_40991) »."""
    etiquette, trouve, numero = chemin.stem.partition("_MVI_")
    return f"{etiquette.replace('_', ' ')} (MVI_{numero})" if trouve else chemin.stem


def afficher_compteurs(zone, total, par_type):
    """Cartes de chiffres : total, puis un chiffre par type de véhicule (les motos seulement s'il y en a)."""
    types = [(cle, nom) for cle, nom in TYPES if cle != "moto" or par_type.get(cle)]
    with zone.container():
        colonnes = st.columns(1 + len(types))
        colonnes[0].metric("Total compté", total)
        for colonne, (cle, nom) in zip(colonnes[1:], types):
            colonne.metric(nom, par_type.get(cle, 0))


st.title("🚗 Comptage de véhicules")
st.caption("Détection YOLO, suivi ByteTrack et comptage au passage d'une ligne virtuelle.")
try:
    sante = client.sante()
except ErreurApi as erreur:
    st.error(f"L'API ne répond pas. Lancez-la d'abord (voir le README). Détail : {erreur}")
    st.stop()

with st.sidebar:
    st.header("À propos")
    st.write("1. Vous choisissez une vidéo de circulation.\n"
             "2. Vous placez la ligne en travers de la route.\n"
             "3. Chaque véhicule qui la franchit est compté une seule fois, avec son type.")
    st.caption(f"Version {sante['version']} · modèle : {Path(config.MODEL).name}")

onglet_analyse, onglet_resultats, onglet_suivi = st.tabs(["Analyser une vidéo", "Résultats", "Surveillance"])

with onglet_analyse:
    demos = service.videos_demo()
    source = "Envoyer un fichier"
    if demos:
        source = st.radio("1. Choisir une vidéo de circulation",
                          ["Vidéo de démonstration", "Envoyer un fichier"], horizontal=True)
    nom = contenu = None
    if source == "Vidéo de démonstration":
        choix = st.selectbox("Vidéo de démonstration", demos, format_func=libelle_demo)
        nom, contenu = choix.name, choix.read_bytes()
    else:
        fichier = st.file_uploader("Vidéo à analyser" if demos else "1. Choisir une vidéo de circulation",
                                   type=["mp4", "avi", "mov", "mkv", "webm"])
        if fichier:
            nom, contenu = fichier.name, fichier.getvalue()
    reglage = service.reglage_ligne(nom) if nom else None     # ligne déjà connue pour cette vidéo ?
    defaut_y, defaut_min, defaut_max = reglage or (float(config.LINE_REL[0][1]),
                                                   float(config.LINE_REL[0][0]),
                                                   float(config.LINE_REL[1][0]))
    gauche, droite = st.columns([1, 2], gap="large")
    with gauche:
        st.subheader("2. Placer la ligne")
        st.caption("Ligne déjà placée pour cette vidéo : vous pouvez la modifier." if reglage else
                   "Elle doit couper toutes les voies, là où les véhicules sont assez gros.")
        ligne_y = st.slider("Hauteur de la ligne", 0.05, 0.95, defaut_y, 0.01, key=f"y-{source}-{nom}",
                            help="0 = en haut de l'image, 1 = en bas.")
        x_min, x_max = st.slider("De gauche à droite", 0.0, 1.0, (defaut_min, defaut_max), 0.01,
                                 key=f"x-{source}-{nom}",
                                 help="Début et fin de la ligne dans la largeur de l'image.")
        st.subheader("3. Lancer")
        lancer = st.button("Lancer le comptage", disabled=contenu is None, type="primary",
                           use_container_width=True)
        barre = st.empty()
    with droite:
        zone_image = st.empty()          # première image avant l'analyse, puis la vidéo en direct
        zone_compteurs = st.empty()
        if contenu is None:
            zone_image.info("Choisissez une vidéo : sa première image s'affichera ici avec la ligne.")
        else:
            with tempfile.TemporaryDirectory() as dossier:
                chemin = Path(dossier) / nom
                chemin.write_bytes(contenu)
                image = premiere_image(chemin)
            if image is None:
                zone_image.warning("Cette vidéo ne se lit pas.")
            else:
                zone_image.image(dessiner_ligne(image, ligne_y, x_min, x_max),
                                 caption="Première image et ligne de comptage")
    if lancer:
        resultat = None
        progression = barre.progress(0.0, text="Envoi de la vidéo...")
        try:
            for message in client.envoyer_en_direct(nom, contenu, ligne_y, x_min, x_max):
                if message["type"] == "image":
                    zone_image.image(message["jpeg"], caption="Analyse en cours")
                    afficher_compteurs(zone_compteurs, message["total"], message["par_type"])
                    avance = min(message["numero"] / max(message["images"], 1), 1.0)
                    progression.progress(avance, text=f"Image {message['numero']} sur {message['images']}")
                else:
                    resultat = message["resultat"]
        except ErreurApi as erreur:
            barre.empty()
            st.error(str(erreur))
        else:
            barre.empty()
            if resultat:
                afficher_compteurs(zone_compteurs, resultat["total"], resultat["par_type"])
                with gauche:
                    st.success(f"Analyse n° {resultat['id']} terminée : {resultat['total']} véhicules "
                               f"comptés en {resultat['temps_calcul_s']} s. "
                               "Détail dans l'onglet « Résultats ».")

with onglet_resultats:
    try:
        analyses = client.analyses()
    except ErreurApi as erreur:
        st.error(str(erreur))
        analyses = []
    if not analyses:
        st.info("Aucune analyse pour l'instant.")
    else:
        choix = st.selectbox(
            "Analyse", analyses,
            format_func=lambda a: f"n° {a['id']} · {a['nom_fichier']} · {a['total']} véhicules")
        detail = client.analyse(choix["id"])
        colonnes = st.columns(1 + len(detail["par_type"]))
        colonnes[0].metric("Total", detail["total"])
        for colonne, (type_, n) in zip(colonnes[1:], sorted(detail["par_type"].items())):
            colonne.metric(type_, n)
        minutes = pd.DataFrame(client.minutes(choix["id"]))
        if not minutes.empty:
            st.subheader("Passages par minute de vidéo")
            st.bar_chart(minutes.pivot_table(index="minute", columns="type", values="n", fill_value=0))
        st.subheader("Chaque passage")
        passages = pd.DataFrame(detail["passages"])
        if not passages.empty:
            passages["sens"] = passages["sens"].map({1: "sens 1", -1: "sens 2"})
        st.dataframe(passages, use_container_width=True)

with onglet_suivi:
    try:
        sante, stats = client.sante(), client.stats()
    except ErreurApi as erreur:
        st.error(str(erreur))
    else:
        a, b, c, d = st.columns(4)
        a.metric("Version", sante["version"])
        b.metric("Analyses faites", stats["analyses"])
        c.metric("Véhicules comptés", stats["vehicules_comptes"])
        d.metric("Images par seconde", stats["images_par_seconde"])
        st.caption("Le critère d'acceptation de l'étude de conception est d'au moins 15 images par seconde.")
