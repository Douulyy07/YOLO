"""API de comptage : on envoie une vidéo, on reçoit les passages comptés.

Lancer : python -m uvicorn comptage.api:app --port 8000   (documentation sur /docs)
La clé API se règle avec la variable d'environnement COMPTAGE_API_KEY.
"""
import base64
import json
import logging
import os
import secrets
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from comptage import __version__, config, service, storage

logger = logging.getLogger("comptage.api")

EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm"}
TAILLE_MAX_MO = int(os.environ.get("COMPTAGE_MAX_MO", "200"))


class AnalyseOut(BaseModel):
    id: int
    nom_fichier: str
    total: int
    par_type: dict
    fps: float
    images: int
    duree_s: float
    temps_calcul_s: float


class Sante(BaseModel):
    status: str
    version: str


def _recevoir(video: UploadFile, dossier: str) -> Path:
    """Enregistre la vidéo reçue dans `dossier` après avoir vérifié son format et sa taille."""
    nom = Path(video.filename or "video").name
    if Path(nom).suffix.lower() not in EXTENSIONS:
        raise HTTPException(400, f"format non accepté : {sorted(EXTENSIONS)}")
    chemin = Path(dossier) / nom
    taille = 0
    with open(chemin, "wb") as f:
        while bloc := video.file.read(1024 * 1024):
            taille += len(bloc)
            if taille > TAILLE_MAX_MO * 1024 * 1024:
                raise HTTPException(413, f"vidéo trop grosse (maximum {TAILLE_MAX_MO} Mo)")
            f.write(bloc)
    return chemin


def _ligne(ligne_y, x_min, x_max):
    return ((x_min, ligne_y), (x_max, ligne_y))


def create_app(detecteur=None, db_path=None) -> FastAPI:
    """Fabrique l'application. `detecteur` permet de remplacer YOLO dans les tests."""
    app = FastAPI(title="Comptage de véhicules", version=__version__)
    app.state.detecteur = detecteur
    app.state.db_path = db_path

    def chemin_db() -> str:
        return str(app.state.db_path or os.environ.get("COMPTAGE_DB", config.ROOT / "data" / "comptage.db"))

    def verifier_cle(x_api_key: Optional[str] = Header(default=None)) -> None:
        attendue = os.environ.get("COMPTAGE_API_KEY", "")
        if not attendue:
            raise HTTPException(503, "clé API non configurée sur le serveur")
        if x_api_key is None or not secrets.compare_digest(x_api_key, attendue):
            raise HTTPException(401, "clé API absente ou incorrecte")

    def base():
        conn = storage.connecter(chemin_db())
        try:
            yield conn
        finally:
            conn.close()

    @app.get("/health", response_model=Sante)
    def sante():
        return {"status": "ok", "version": __version__}

    @app.post("/v1/analyses", response_model=AnalyseOut, dependencies=[Depends(verifier_cle)])
    def analyser(video: UploadFile = File(...),
                 ligne_y: float = Form(config.LINE_REL[0][1]),
                 x_min: float = Form(config.LINE_REL[0][0]),
                 x_max: float = Form(config.LINE_REL[1][0]),
                 conn=Depends(base)):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = _recevoir(video, dossier)
            nom = chemin.name
            try:
                resultat = service.analyse_video(chemin, app.state.detecteur,
                                                 ligne_rel=_ligne(ligne_y, x_min, x_max))
            except ValueError as erreur:
                raise HTTPException(400, str(erreur))
        analyse_id = storage.enregistrer(conn, nom, resultat)
        logger.info("analyse %s : %s passages, %.1f s de calcul pour %s images",
                    analyse_id, resultat["total"], resultat["temps_calcul_s"],
                    resultat["images_traitees"])
        return {"id": analyse_id, "nom_fichier": nom, **{k: resultat[k] for k in (
            "total", "par_type", "fps", "images", "duree_s", "temps_calcul_s")}}

    @app.post("/v1/analyses/flux", dependencies=[Depends(verifier_cle)])
    def analyser_en_direct(video: UploadFile = File(...),
                           ligne_y: float = Form(config.LINE_REL[0][1]),
                           x_min: float = Form(config.LINE_REL[0][0]),
                           x_max: float = Form(config.LINE_REL[1][0])):
        """Comme POST /v1/analyses, mais la réponse arrive au fil de l'analyse (une ligne JSON par
        image traitée : image annotée en base64 et compteurs), puis une ligne finale avec le résultat."""
        dossier = tempfile.mkdtemp()
        try:
            chemin = _recevoir(video, dossier)
            service.video_info(chemin)                      # vidéo lisible ?
            service.ligne_en_pixels(_ligne(ligne_y, x_min, x_max), 1, 1)   # ligne valide ?
        except ValueError as erreur:
            shutil.rmtree(dossier, ignore_errors=True)
            raise HTTPException(400, str(erreur))
        except HTTPException:
            shutil.rmtree(dossier, ignore_errors=True)
            raise

        def lignes():
            try:
                for morceau in service.analyse_video_flux(
                        chemin, app.state.detecteur, ligne_rel=_ligne(ligne_y, x_min, x_max),
                        annoter=True):
                    if morceau["type"] == "image":
                        morceau["jpeg"] = base64.b64encode(morceau["jpeg"]).decode("ascii")
                        yield json.dumps(morceau) + "\n"
                        continue
                    resultat = morceau["resultat"]
                    conn = storage.connecter(chemin_db())   # ouverte ici : le flux change de thread
                    try:
                        analyse_id = storage.enregistrer(conn, chemin.name, resultat)
                    finally:
                        conn.close()
                    logger.info("analyse %s (en direct) : %s passages, %.1f s de calcul pour %s images",
                                analyse_id, resultat["total"], resultat["temps_calcul_s"],
                                resultat["images_traitees"])
                    yield json.dumps({"type": "fin", "resultat": {
                        "id": analyse_id, "nom_fichier": chemin.name,
                        **{k: resultat[k] for k in ("total", "par_type", "fps", "images", "duree_s",
                                                    "temps_calcul_s")}}}) + "\n"
            except Exception as erreur:        # la réponse est déjà partie : on l'écrit dans le flux
                logger.exception("analyse en direct interrompue")
                yield json.dumps({"type": "erreur", "detail": str(erreur)}) + "\n"
            finally:
                shutil.rmtree(dossier, ignore_errors=True)

        return StreamingResponse(lignes(), media_type="application/x-ndjson")

    @app.get("/v1/analyses", dependencies=[Depends(verifier_cle)])
    def liste(conn=Depends(base)):
        return storage.lister(conn)

    @app.get("/v1/analyses/{analyse_id}", dependencies=[Depends(verifier_cle)])
    def une_analyse(analyse_id: int, conn=Depends(base)):
        analyse = storage.lire(conn, analyse_id)
        if analyse is None:
            raise HTTPException(404, "analyse introuvable")
        return {**analyse, "passages": storage.passages(conn, analyse_id)}

    @app.get("/v1/analyses/{analyse_id}/minutes", dependencies=[Depends(verifier_cle)])
    def par_minute(analyse_id: int, conn=Depends(base)):
        if storage.lire(conn, analyse_id) is None:
            raise HTTPException(404, "analyse introuvable")
        return storage.passages_par_minute(conn, analyse_id)

    @app.get("/v1/stats", dependencies=[Depends(verifier_cle)])
    def stats(conn=Depends(base)):
        return storage.statistiques(conn)

    return app


app = create_app()
