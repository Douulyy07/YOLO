"""Interface Streamlit : envoyer une vidéo, voir les passages comptés, surveiller le service.

Lancer : python -m streamlit run ui/app.py   (l'API doit tourner, voir le README)
"""
import tempfile
from pathlib import Path

import cv2
import pandas as pd
import streamlit as st

from comptage import config
from comptage.client import ClientApi, ErreurApi
from comptage.service import premiere_image

st.set_page_config(page_title="Comptage de véhicules", layout="wide")
client = ClientApi()


def dessiner_ligne(image, ligne_y, x_min, x_max):
    h, w = image.shape[:2]
    sortie = image.copy()
    cv2.line(sortie, (int(x_min * w), int(ligne_y * h)), (int(x_max * w), int(ligne_y * h)),
             (255, 255, 255), 3)
    return cv2.cvtColor(sortie, cv2.COLOR_BGR2RGB)


st.title("Comptage de véhicules")
try:
    client.sante()
except ErreurApi as erreur:
    st.error(f"L'API ne répond pas. Lancez-la d'abord (voir le README). Détail : {erreur}")
    st.stop()

onglet_analyse, onglet_resultats, onglet_suivi = st.tabs(["Analyser une vidéo", "Résultats", "Surveillance"])

with onglet_analyse:
    st.write("Choisissez une vidéo de circulation, placez la ligne de comptage sur la route "
             "(elle doit couper toutes les voies, là où les véhicules sont assez gros), puis lancez.")
    fichier = st.file_uploader("Vidéo", type=["mp4", "avi", "mov", "mkv", "webm"])
    gauche, droite = st.columns([1, 2])
    with gauche:
        ligne_y = st.slider("Hauteur de la ligne", 0.05, 0.95, float(config.LINE_REL[0][1]), 0.01)
        x_min, x_max = st.slider("De gauche à droite", 0.0, 1.0,
                                 (float(config.LINE_REL[0][0]), float(config.LINE_REL[1][0])), 0.01)
    contenu = fichier.getvalue() if fichier else None
    with droite:
        if contenu:
            with tempfile.TemporaryDirectory() as dossier:
                chemin = Path(dossier) / fichier.name
                chemin.write_bytes(contenu)
                image = premiere_image(chemin)
            if image is None:
                st.warning("Cette vidéo ne se lit pas.")
            else:
                st.image(dessiner_ligne(image, ligne_y, x_min, x_max),
                         caption="Première image et ligne de comptage")
    if st.button("Lancer le comptage", disabled=contenu is None, type="primary"):
        with st.spinner("Analyse en cours, cela peut durer quelques minutes..."):
            try:
                resultat = client.envoyer(fichier.name, contenu, ligne_y, x_min, x_max)
            except ErreurApi as erreur:
                st.error(str(erreur))
            else:
                st.success(f"Analyse n° {resultat['id']} terminée : {resultat['total']} véhicules comptés "
                           f"en {resultat['temps_calcul_s']} s.")
                st.json(resultat["par_type"])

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
