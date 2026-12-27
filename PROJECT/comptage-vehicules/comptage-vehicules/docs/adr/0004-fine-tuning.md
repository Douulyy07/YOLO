# ADR 0004 : fine-tuning du modèle (candidat C4)

Date : 27 décembre 2026. Statut : accepté.

## Contexte

Avec le modèle pré-entraîné, le rappel sous la pluie (0,84) et la nuit (0,73 à 0,75) était faible. L'étude prévoyait un
fine-tuning seulement si les critères n'étaient pas atteints. Les critères de jour étaient atteints (C3 à 3,8 %
d'erreur), mais nous avons voulu essayer pour améliorer les conditions difficiles.

## Décision

On ré-entraîne légèrement `yolo26n` sur des images d'UA-DETRAC :

- données : uniquement les séquences de réglage (une sur six, soit 16 séquences). Les séquences de test ne sont jamais
  utilisées, ni à l'entraînement ni à la validation. Une séquence de réglage sur quatre sert à la validation ;
- les annotations sont converties au format YOLO avec les mêmes numéros de classe que COCO (voiture 2, bus 5, poids lourd 7),
  ce qui laisse le reste du projet inchangé (`python -m comptage.run exportyolo`) ;
- les zones « ignorées » des annotations (véhicules non annotés) sont cachées en gris dans les images d'entraînement,
  pour ne pas apprendre au modèle que ces véhicules n'existent pas ;
- entraînement sur Google Colab (GPU), peu d'époques avec les premières couches gelées, pour limiter le sur-apprentissage
  avec si peu de séquences. Les réglages exacts sont dans `docs/fiche-modele.md` ;
- le résultat est `models/comptage-yolo.pt`.

## Résultat (mêmes 14 séquences de test, mêmes lignes)

| Conditions | C3 (erreur / rappel) | C4 (erreur / rappel) |
|---|---|---|
| Jour couvert | 4,5 % / 0,935 | 0,2 % / 0,991 |
| Jour ensoleillé | 0,8 % / 0,984 | 0,0 % / 0,992 |
| Pluie | 1,2 % / 0,836 | 8,8 % / 0,918 |
| Nuit | 23,7 % / 0,728 | 21,0 % / 0,778 |

Sous la pluie, le « 1,2 % » de C3 est trompeur : il rate des véhicules, compensés par des comptés en trop. C4 trouve plus de
véhicules (rappel 0,92) mais invente un peu (précision 0,84).

## Conséquences

- Le fine-tuning améliore le jour et le rappel partout. La nuit reste le point faible.
- Limite importante : nous avons séparé réglage et test par séquence, pas par caméra. Des séquences de la même caméra
  sont à la fois dans l'entraînement et dans le test, donc l'avantage de C4 est probablement un peu optimiste.
- Avec trois poids lourds seulement dans les séquences de jour, C4 n'en compte aucun (3 manqués) : trop peu d'exemples
  pour conclure.
