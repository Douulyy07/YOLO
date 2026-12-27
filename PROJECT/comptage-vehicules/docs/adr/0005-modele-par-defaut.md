# ADR 0005 : le modèle fine-tuné est le modèle par défaut de l'application

Date : 27 décembre 2026. Statut : accepté.

## Contexte

L'étude annonce comme critère principal l'erreur relative du comptage total de jour (critère A1). Une première évaluation,
avec les anciennes lignes, donnait C3 devant C4. Nous avions alors prévu de garder C3 par défaut, en suivant la règle
annoncée. Avec les lignes automatiques (ADR 0002), l'évaluation complète donne C4 devant : erreur de 0,2 % contre 3,8 %
pour C3, avec un meilleur rappel et une meilleure précision.

## Décision

Le modèle de l'application est `models/comptage-yolo.pt` (C4). La règle de choix est restée la même, seuls les chiffres ont
changé. Concrètement :

- `config.default_model()` renvoie la variable d'environnement `COMPTAGE_MODEL` si elle existe, sinon le modèle fine-tuné
  s'il est présent, sinon `yolo26n.pt` ;
- dans l'image Docker, `COMPTAGE_MODEL` pointe vers `/app/models/comptage-yolo.pt` ;
- les candidats C1, C2 et C3 utilisent toujours `yolo26n.pt` (`config.BASE_MODEL`), pour que la comparaison reste juste.

## Conséquences

- Le modèle pré-entraîné est encore téléchargé dans l'image Docker : il sert de repli et aux baselines.
- Si le fichier `models/comptage-yolo.pt` manque, l'application marche quand même avec le modèle pré-entraîné.
- Pour changer de modèle sans modifier le code : `COMPTAGE_MODEL=autre.pt`.
