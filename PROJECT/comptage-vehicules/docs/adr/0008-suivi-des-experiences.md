# ADR 0008 : suivi des expériences (MLflow) et des données (DVC)

Date : 30 décembre 2026, mise à jour le 1er janvier 2027. Statut : accepté.

## Contexte

Nous comparons cinq candidats (C0 à C4) avec des réglages différents, sur un jeu de données (UA-DETRAC) qui ne peut
pas être mis sur GitHub. Il faut pouvoir retrouver, pour chaque résultat, les réglages, le code et les données qui l'ont
produit. Jusqu'ici tout était dans `results/metrics.json`, sans vue qui compare les candidats ni trace des données.

## Décision

- **MLflow** : la commande `python -m comptage.run suivi` relit `results/metrics.json` et enregistre un « run » par
  candidat (type, suivi, seuils, modèle, mesures du jour et par condition, fichier de résultats). La base est un
  fichier SQLite dans `results/`. On regarde ensuite les runs avec `mlflow ui`.
- **DVC** : `dvc.yaml` décrit les étapes `prepare` et `evaluate`. Les entrées sont les annotations, les images,
  `lignes.json`, le modèle, le code et les réglages de `comptage/config.py` (graine, découpage, seuils). La sortie est
  `results/metrics.json`, avec `results/resume.json` pour `dvc metrics show`. `dvc repro` relance ce qui a changé.
- Les données ne sont **pas copiées** dans le cache de DVC et ne vont pas sur GitHub : DVC n'enregistre que leur
  empreinte dans `dvc.lock`. Nous n'avons pas de stockage distant (pas de `dvc push`), donc DVC sert ici à prouver
  quelles données, quel code et quels réglages ont donné les résultats, pas à partager les données.
- Les deux outils sont **facultatifs** : ils ne sont ni dans l'image Docker ni dans la CI, et l'application ne les
  utilise pas.
- DVC est initialisé avec `dvc init --no-scm` : notre dossier de travail n'est pas un dépôt git, et l'envoi se fait par
  l'interface web de GitHub. Le fichier `.dvc/config` le dit (`no_scm = True`).

## Conséquences

- On peut comparer C0 à C4 dans une page (MLflow) et vérifier avec `dvc status` que les résultats correspondent bien
  aux données, au code et aux réglages actuels.
- Le premier calcul d'empreinte des images prend du temps (beaucoup de fichiers).
- Les résultats déjà calculés avant l'ajout de DVC ont été enregistrés avec `dvc commit -f`, sans relancer
  `evaluate`, parce que le code de calcul n'avait pas changé. Un `dvc repro` complet reste la façon propre de les
  refaire.
- Lancer `suivi` deux fois crée deux runs MLflow par candidat (on peut supprimer `results/mlflow.db` pour repartir
  de zéro).
- Les mesures de vitesse (critère A5) ne sont pas dans `metrics.json` : elles ne sont ni dans MLflow ni dans DVC.
- Un enseignant qui clone le dépôt ne peut pas relancer `dvc repro` sans télécharger UA-DETRAC ; c'est une limite que
  nous assumons.
