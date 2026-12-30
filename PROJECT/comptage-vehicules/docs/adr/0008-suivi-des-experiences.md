# ADR 0008 : suivi des expériences avec MLflow, sans DVC

Date : 30 décembre 2026. Statut : accepté.

## Contexte

Nous comparons cinq candidats (C0 à C4) avec des réglages différents. Il faut pouvoir retrouver, pour chacun, ses
réglages et ses mesures. Jusqu'ici tout était dans `results/metrics.json`, lisible avec la commande `resume`, mais sans
vue qui compare les candidats côte à côte.

## Décision

- **MLflow** : la commande `python -m comptage.run suivi` relit `results/metrics.json` et enregistre un « run » par
  candidat (type, suivi, seuils, modèle, mesures du jour et par condition, fichier de résultats). La base est un
  fichier SQLite dans `results/`. On regarde ensuite les runs avec `mlflow ui`.
- MLflow est **facultatif** : il n'est ni dans l'image Docker ni dans la CI, et l'application ne l'utilise pas. Il
  sert à comparer les expériences, pas à faire tourner le service.
- **Pas de DVC.** Les images et annotations d'UA-DETRAC ne peuvent pas être mises sur GitHub (licence, taille) et nous
  les téléchargeons à la main. DVC demanderait un stockage distant que nous n'avons pas, pour un jeu de données qui ne
  change pas. La reproductibilité vient de la graine fixe (42), du découpage par séquence écrit dans le code et des
  commandes `prepare` et `evaluate`.

## Conséquences

- On peut comparer C0 à C4 dans une page, avec leurs réglages.
- Les runs sont créés à partir de résultats déjà calculés : lancer `suivi` deux fois crée deux runs par candidat
  (on peut supprimer le fichier `results/mlflow.db` pour repartir de zéro).
- Les mesures de vitesse (critère A5) ne sont pas dans `metrics.json` : elles ne sont donc pas dans MLflow.
- Le suivi des données (DVC) n'est pas fait ; c'est une limite que nous assumons.
