# Comptage de véhicules avec YOLO

Projet du module « Développement et déploiement d'applications intelligentes » (EMSI).
Groupe : Douaa Ahmito, Mohamed Nacer Jouraai, Yassir Ouahla.

On envoie une vidéo de circulation, le système détecte les véhicules avec YOLO (modèle pré-entraîné sur COCO),
les suit d'une image à l'autre avec ByteTrack et compte ceux qui franchissent une ligne tracée sur la route.
Le résultat est rangé dans une base SQLite et affiché dans une interface : total, répartition par type
(voiture, bus, poids lourd), passages par minute. L'étude de conception est dans `docs/etude-de-conception.md`.

## Lancer avec Docker (la façon la plus simple)

Il faut Docker Desktop, démarré. Dans PowerShell, à la racine du dépôt :

```powershell
Copy-Item .env.example .env
```

Ouvrir `.env` et remplacer `changez-moi` par une clé de votre choix (c'est la clé de l'API). Puis :

```powershell
docker compose up --build
```

La première construction prend plusieurs minutes (PyTorch et le modèle YOLO sont téléchargés dans l'image).
Quand les deux services sont démarrés :

- l'interface : http://localhost:8501
- la documentation de l'API : http://localhost:8000/docs

Dans l'interface : onglet « Analyser une vidéo », choisir un fichier mp4, placer la ligne sur la route
(elle doit couper toutes les voies, là où les véhicules sont assez gros), puis « Lancer le comptage ».
Sur un processeur sans carte graphique, comptez à peu près autant de temps que la durée de la vidéo, voire plus :
pour essayer, prenez une vidéo courte (10 à 30 secondes).

Pour arrêter : `docker compose down` (les analyses restent dans le volume `donnees` ; `docker compose down -v`
les efface).

## Lancer sans Docker

Python 3.10 ou plus. Sur le PC de l'école `pip.exe` est bloqué : toujours passer par `python -m pip`.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install ultralytics lap
Copy-Item .env.example .env
```

Dans un premier terminal (la clé doit être la même que dans `.env`) :

```powershell
$env:COMPTAGE_API_KEY = "changez-moi"
python -m uvicorn comptage.api:app --port 8000
```

Dans un second terminal, même environnement activé :

```powershell
$env:COMPTAGE_API_KEY = "changez-moi"
python -m streamlit run ui/app.py
```

## L'API

Toutes les routes `/v1` demandent l'en-tête `X-API-Key`. Sans clé configurée sur le serveur, elles répondent 503.

| Route | Rôle |
|---|---|
| `GET /health` | le service répond, version (sans clé) |
| `POST /v1/analyses` | envoie une vidéo (champs `video`, `ligne_y`, `x_min`, `x_max`), renvoie le comptage |
| `GET /v1/analyses` | liste des analyses |
| `GET /v1/analyses/{id}` | une analyse et tous ses passages |
| `GET /v1/analyses/{id}/minutes` | passages par minute et par type |
| `GET /v1/stats` | surveillance : nombre d'analyses, images traitées par seconde |

Codes d'erreur : 400 (format ou vidéo illisible, ligne hors de l'image), 401 (clé fausse ou absente),
404 (analyse inconnue), 413 (vidéo de plus de 200 Mo), 503 (clé non configurée).

## Tests

```powershell
python -m pytest
python -m ruff check .
```

Les tests n'ont pas besoin de YOLO : un faux détecteur remplace le modèle. Ils couvrent la géométrie de la ligne,
les compteurs, les métriques, la lecture des annotations, l'analyse d'une vidéo, la base SQLite, l'API et l'interface.

## Évaluer sur UA-DETRAC (pour mesurer la qualité)

Le jeu de données UA-DETRAC n'est pas dans le dépôt (voir l'étude de conception). Le télécharger depuis
https://sites.google.com/view/daweidu/projects/ua-detrac puis ranger :

```
data/ua-detrac/images/MVI_20011/img00001.jpg ...
data/ua-detrac/annotations/MVI_20011.xml
```

```powershell
python -m comptage.run prepare                       # comptage de référence tiré des annotations
python -m comptage.run evaluate --every 6 --only C2_yolo_bytetrack C3_yolo_bytetrack_regle
python -m comptage.run tovideo MVI_20011 --max-frames 300   # séquence d'images -> vidéo mp4 pour l'interface
python -m comptage.run annotate MVI_20011 --max-frames 300  # vidéo avec boîtes, identifiants et compteurs
```

`evaluate` écrit `results/metrics.json`. Les candidats comparés sont C0 (soustraction de fond), C1 (YOLO sans suivi),
C2 (YOLO + ByteTrack) et C3 (C2 avec seuils réglés et vote sur le type). La ligne de comptage est
`config.LINE`, avec une ligne propre à certaines séquences dans `config.LINES`.

## Organisation du code

| Fichier | Rôle |
|---|---|
| `comptage/config.py` | tous les réglages (modèle, seuils, ligne, découpage) |
| `comptage/geometry.py`, `counting.py` | position par rapport à la ligne, compteurs |
| `comptage/detect.py` | YOLO + ByteTrack sur des images ou une vidéo |
| `comptage/service.py` | analyse d'une vidéo de bout en bout |
| `comptage/storage.py` | base SQLite |
| `comptage/api.py` | l'API FastAPI |
| `comptage/client.py` | client Python de l'API, utilisé par l'interface |
| `ui/app.py` | l'interface Streamlit |
| `comptage/data.py`, `evaluate.py`, `candidates.py`, `pipeline.py`, `run.py` | évaluation sur UA-DETRAC |
| `Dockerfile`, `compose.yaml` | l'image et les deux services (API, interface) |
| `.github/workflows/ci.yml` | tests et construction de l'image à chaque push |

## Limites

- Sur un processeur, l'analyse est plus lente que le temps réel.
- La ligne de comptage se règle à la main pour chaque caméra : une mauvaise position fausse beaucoup le résultat.
- Les motos ne sont pas évaluées (UA-DETRAC n'a pas cette catégorie), et les bus de couloir très longs peuvent être comptés deux fois.
- Les statistiques d'Ultralytics sont coupées (`sync=False`) pour que l'application ne transmette rien à l'extérieur.
