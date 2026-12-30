# ADR 0006 : architecture (API, interface, base SQLite, Docker)

Date : 27 décembre 2026. Statut : accepté.

## Contexte

Le professeur doit pouvoir lancer le projet sur son PC avec une seule commande, sans installer Python ni YOLO.
Le système doit recevoir une vidéo, compter, garder les résultats et les afficher.

## Décisions

- **API FastAPI** : une route pour analyser une vidéo, d'autres pour lister, lire et surveiller. Les routes `/v1` demandent
  une clé dans l'en-tête `X-API-Key` (variable `COMPTAGE_API_KEY`). Sans clé configurée sur le serveur, elles
  répondent 503. La taille d'une vidéo est limitée à 200 Mo. Une seconde route, `/v1/analyses/flux`, fait la même
  analyse mais renvoie les images annotées au fur et à mesure (une ligne JSON par image), pour que l'interface
  montre la vidéo en cours d'analyse. Les images sont réduites (640 px de large, JPEG) pour rester légères.
- **Interface Streamlit** : trois onglets (analyser une vidéo en plaçant la ligne puis la regarder défiler avec les cadres et le compteur, résultats, surveillance). Elle parle à
  l'API par un petit client Python, pour que les deux se testent séparément.
- **SQLite** : une base d'un seul fichier suffit pour quelques analyses. On garde le résultat du comptage (passages par
  type et par minute), pas la vidéo : elle est écrite dans un dossier temporaire supprimé après l'analyse.
- **Docker** : une seule image pour les deux services, lancés avec `docker compose up`. PyTorch est installé en version
  processeur (beaucoup plus légère). Les poids YOLO sont dans l'image : elle marche sans Internet.
- **Ultralytics** : la remontée de statistiques est coupée (`yolo settings sync=False`) pour que l'application ne
  transmette rien à l'extérieur.
- **Intégration continue** (GitHub Actions) : à chaque envoi, vérification du style (ruff), tests, construction de l'image.
  L'image est publiée sur ghcr.io seulement quand on pousse un tag `v...`.

## Conséquences

- Vitesse : dans Docker (processeur, sous WSL), quatre mesures sur la même vidéo de 300 images ont donné de 14 à 23
  images par seconde (environ 18 en moyenne), pour 15 visées. Une mesure plus ancienne était de 5 : la vitesse dépend de
  la charge du PC. Le critère A5 est atteint en moyenne, pas à chaque mesure. Une vidéo de 12 secondes prend entre 13 et
  22 secondes.
- SQLite ne convient pas à de nombreux utilisateurs en même temps ; pour un vrai déploiement il faudrait une autre base.
- Le suivi se remet à zéro à chaque vidéo : un modèle est rechargé pour chacune.
