# ADR 0002 : une ligne de comptage par séquence, choisie automatiquement

Date : 27 décembre 2026. Statut : accepté.

## Contexte

Le comptage dépend entièrement de la position de la ligne : un véhicule n'est compté que s'il la traverse. Notre première
version utilisait une seule ligne horizontale pour toutes les séquences (de (330, 300) à (960, 300)).

Les séquences viennent de caméras différentes. Sur certaines, la ligne était mal placée : sur la séquence MVI_63552, les
véhicules roulent presque parallèlement à la ligne, qui n'était coupée que par hasard (39 passages de référence au
lieu de 113 avec une ligne bien placée). Les mauvais résultats que nous avions pris pour un effet de la pluie venaient
en grande partie de là.

Nous avions aussi réglé à la main les lignes de quatre séquences (MVI_39051, 39311, 39371 et 39501) après avoir vu leurs
erreurs. C'est un réglage fait en regardant les résultats, ce qui n'est pas propre.

## Décision

La ligne de chaque séquence est choisie par une règle automatique, la même pour les 100 séquences
(`python -m comptage.run ligne toutes --ecrire`, résultat dans `lignes.json`). La règle utilise seulement les annotations
du jeu de données, jamais les résultats de YOLO :

1. on essaie des lignes horizontales (de 30 % à 95 % de la hauteur de l'image) et des lignes verticales (de 5 % à 95 % de
   la largeur), tous les 10 pixels ;
2. pour chaque position, on compte les véhicules annotés qui la traversent, en ne gardant que ceux dont la boîte
   fait au moins 35 pixels de haut à cet endroit (plus petits, YOLO ne les voit pas) ;
3. on garde la position qui en compte le plus, au milieu du plateau si plusieurs positions sont presque aussi bonnes ;
4. la ligne est verticale seulement si elle donne au moins 1,3 fois plus de passages que la meilleure horizontale
   (circulation qui va surtout de gauche à droite) ;
5. la ligne s'étend sur les passages observés (percentiles 2 à 98, plus 20 pixels de marge).

Le comptage de référence applique la même ligne aux trajectoires annotées. YOLO sert toujours à tout compter.

## Conséquences

- Plus de réglage à la main après coup, et l'évaluation est plus juste : les séquences de test ont maintenant de 12 à 320
  passages de référence, avec 660 passages pour les 7 séquences de jour.
- 4 séquences ont moins de 10 passages (MVI_20032, 39811, 39861, 40774) : un pourcentage n'y veut rien dire. Aucune n'est dans nos
  séquences de test.
- Dans l'interface de l'application, l'utilisateur place lui-même la ligne sur l'image : la règle ne sert qu'à évaluer
  sur UA-DETRAC.
- La règle utilise les annotations, donc elle ne peut pas servir sur une vidéo sans annotations.
