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
La première image est alors remplacée par la vidéo qui défile : on voit les cadres autour des véhicules, leur
numéro, la ligne et le nombre de véhicules comptés qui monte au fur et à mesure. À la fin, le résultat s'affiche.
Si le dossier `videos-demo` contient des vidéos, l'interface propose un menu « Vidéo de démonstration » (jour, nuit,
pluie...) avec la ligne déjà placée ; on peut toujours envoyer un fichier à la place. Ces vidéos ne sont pas sur
GitHub (elles viennent d'UA-DETRAC) : voir `videos-demo/LISEZMOI.md` pour les fabriquer.
Pour garder l'analyse rapide, une image sur trois est affichée (le comptage, lui, utilise toutes les images). Sur un PC
plus puissant, on peut changer `COMPTAGE_AFFICHAGE` dans `.env` (1 = toutes les images).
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
| `POST /v1/analyses/flux` | comme la précédente, mais la réponse arrive au fil de l'analyse : une ligne JSON par image (image annotée en base64, compteurs), puis une ligne finale avec le résultat |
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
python -m comptage.run ligne toutes --ecrire        # une ligne de comptage par séquence, d'après les annotations
python -m comptage.run prepare                       # comptage de référence tiré des annotations
python -m comptage.run evaluate --every 6            # tous les candidats, sur 1 séquence de test sur 6
python -m comptage.run resume                        # résultats par condition, par séquence et par type
python -m comptage.run suivi                         # (facultatif) enregistre les résultats dans MLflow
python -m comptage.run tovideo MVI_20011 --max-frames 300   # séquence d'images -> vidéo mp4 pour l'interface
python -m comptage.run demo                                 # les vidéos de démonstration (dossier videos-demo)
python -m comptage.run annotate MVI_20011 --max-frames 300  # vidéo avec boîtes, identifiants et compteurs
```

`evaluate` écrit `results/metrics.json` (on peut ajouter `--only C2_yolo_bytetrack ...` pour ne relancer que
certains candidats, les autres résultats sont gardés). Les candidats comparés sont C0 (soustraction de fond),
C1 (YOLO sans suivi), C2 (YOLO + ByteTrack), C3 (C2 avec seuils réglés et vote sur le type) et C4 (comme C3,
avec le modèle fine-tuné). Les lignes de comptage sont dans `lignes.json` : elles sont choisies automatiquement à partir
des annotations (jamais à partir des résultats de YOLO), voir `docs/adr/0002-ligne-de-comptage-automatique.md`.

### Fine-tuning (candidat C4)

```powershell
python -m comptage.run exportyolo        # jeu de données au format YOLO, séquences de réglage seulement
```

La commande crée `results/yolo_dataset.zip`. L'entraînement se fait sur Google Colab (GPU), avec les réglages décrits
dans `docs/fiche-modele.md`. Le fichier obtenu est rangé dans `models/comptage-yolo.pt` : c'est le modèle utilisé
par l'application. Sans ce fichier, l'application utilise `yolo26n.pt` (modèle pré-entraîné).

### Résultats (jour, 7 séquences de test, 660 passages réels)

| Candidat | Compté | Erreur | Rappel | Précision |
|---|---|---|---|---|
| C0 : soustraction de fond | 2630 | +299 % | 0,995 | 0,250 |
| C1 : YOLO sans suivi | 2381 | +261 % | 0,997 | 0,276 |
| C2 : YOLO + ByteTrack | 644 | -2,4 % | 0,959 | 0,983 |
| C3 : C2 + seuils réglés | 635 | -3,8 % | 0,944 | 0,981 |
| C4 : modèle fine-tuné | 659 | -0,2 % | 0,991 | 0,992 |

Les résultats de nuit et de pluie, par type de véhicule et les limites sont dans `docs/fiche-modele.md`.

### Suivi des expériences avec MLflow (facultatif)

Après `evaluate`, on peut ranger les résultats de chaque candidat (réglages et mesures) dans MLflow pour les comparer :

```powershell
python -m pip install mlflow
python -m comptage.run suivi                         # un « run » par candidat, lu dans results/metrics.json
python -m mlflow ui --backend-store-uri sqlite:///results/mlflow.db   # puis ouvrir http://localhost:5000
```

Rien n'est recalculé et l'application n'en dépend pas : tout reste dans `results/` (ignoré par git).

### Suivi des données et des étapes avec DVC (facultatif)

`dvc.yaml` décrit les deux étapes du projet, `prepare` puis `evaluate`, avec leurs entrées (annotations, images,
`lignes.json`, modèle, code, réglages de `config.py`) et leurs sorties (`results/metrics.json`). DVC garde l'empreinte de
tout ça dans `dvc.lock`. Les images d'UA-DETRAC ne sont pas sur GitHub : seule leur empreinte y est.

```powershell
python -m pip install dvc
dvc init --no-scm          # une seule fois (crée le dossier .dvc)
dvc repro                  # lance prepare puis evaluate, seulement si quelque chose a changé
dvc status                 # dit si les données, le code ou les réglages ont changé depuis le dernier calcul
dvc metrics show           # erreur, biais, rappel et précision de chaque candidat (results/resume.json)
dvc dag                    # dessine l'ordre des étapes
```

`evaluate` est long (tous les candidats sur les séquences de test). Si les résultats existent déjà et que le code de
calcul n'a pas changé, `python -m comptage.run resume` (crée `results/resume.json`) puis `dvc commit -f` enregistrent
l'état actuel dans `dvc.lock` sans tout relancer. Voir `docs/adr/0008-suivi-des-experiences.md`.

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
| `videos-demo/` | vidéos de démonstration de l'interface (créées avec la commande `demo`, pas sur GitHub) |
| `ui/app.py` | l'interface Streamlit |
| `comptage/data.py`, `evaluate.py`, `candidates.py`, `pipeline.py`, `run.py` | évaluation sur UA-DETRAC |
| `comptage/finetune.py` | préparation des données du fine-tuning |
| `comptage/suivi.py` | enregistrement des résultats dans MLflow (facultatif) |
| `dvc.yaml`, `dvc.lock` | les étapes `prepare` et `evaluate` et l'empreinte des données (DVC, facultatif) |
| `lignes.json` | une ligne de comptage par séquence UA-DETRAC |
| `models/comptage-yolo.pt` | modèle YOLO fine-tuné (candidat C4) |
| `docs/` | étude de conception, fiche modèle, décisions (`docs/adr/`) |
| `Dockerfile`, `compose.yaml` | l'image et les deux services (API, interface) |
| `.github/workflows/ci.yml` | tests et construction de l'image à chaque push (à la racine du dépôt) |

## Limites

- Vitesse sur processeur (Docker) : de 14 à 23 images par seconde sur quatre mesures (environ 18 en moyenne), pour 15
  visées. Elle baisse quand le PC est chargé (une mesure plus ancienne donnait 5). Une vidéo de 12 secondes
  (300 images) prend entre 13 et 22 secondes.
- La ligne de comptage se règle pour chaque caméra : une mauvaise position fausse beaucoup le résultat. Dans l'interface
  on la place à la main ; pour l'évaluation elle est choisie automatiquement à partir des annotations.
- La nuit, l'erreur reste élevée (environ 21 %), et sous la pluie le modèle compte quelques faux véhicules.
- Les motos ne sont pas évaluées (UA-DETRAC n'a pas cette catégorie), et les bus de couloir très longs peuvent être comptés deux fois.
- Les séquences de réglage et de test sont séparées par séquence, pas par caméra.
- Les statistiques d'Ultralytics sont coupées (`sync=False`) pour que l'application ne transmette rien à l'extérieur.
