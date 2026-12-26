"""Petit client Python de l'API : c'est lui que l'interface Streamlit utilise."""
import os

import httpx


class ErreurApi(Exception):
    """L'API a refusé la demande, ou elle est injoignable."""


class ClientApi:
    def __init__(self, url=None, cle=None, http=None):
        self.url = (url or os.environ.get("COMPTAGE_API_URL", "http://localhost:8000")).rstrip("/")
        self.cle = os.environ.get("COMPTAGE_API_KEY", "") if cle is None else cle
        self.http = http or httpx.Client(timeout=900)

    def _appel(self, methode, chemin, **options):
        try:
            r = self.http.request(methode, self.url + chemin, headers={"X-API-Key": self.cle},
                                  **options)
        except httpx.HTTPError as erreur:
            raise ErreurApi(f"API injoignable ({self.url}) : {erreur}") from erreur
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except ValueError:
                detail = r.text
            raise ErreurApi(f"{r.status_code} : {detail}")
        return r.json()

    def sante(self):
        return self._appel("GET", "/health")

    def stats(self):
        return self._appel("GET", "/v1/stats")

    def analyses(self):
        return self._appel("GET", "/v1/analyses")

    def analyse(self, analyse_id):
        return self._appel("GET", f"/v1/analyses/{analyse_id}")

    def minutes(self, analyse_id):
        return self._appel("GET", f"/v1/analyses/{analyse_id}/minutes")

    def envoyer(self, nom, contenu, ligne_y, x_min, x_max):
        return self._appel("POST", "/v1/analyses",
                           files={"video": (nom, contenu, "video/mp4")},
                           data={"ligne_y": ligne_y, "x_min": x_min, "x_max": x_max})
