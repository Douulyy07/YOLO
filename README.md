# YOLO

Dépôt du groupe : Douaa Ahmito, Mohamed Nacer Jouraai, Yassir Ouahla.

- `TP/` : les travaux pratiques
- `PROJECT/comptage-vehicules/` : le projet final, comptage de véhicules avec YOLO

## Lancer le projet final

Il faut Docker Desktop, démarré. Dans PowerShell :

    cd PROJECT/comptage-vehicules
    Copy-Item .env.example .env
    docker compose up --build

Puis ouvrir http://localhost:8501. Le détail est dans le README du dossier
`PROJECT/comptage-vehicules`.
