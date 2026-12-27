# ADR 0001 : YOLO pré-entraîné et ByteTrack pour compter

Date : 27 décembre 2026. Statut : accepté.

## Contexte

Il faut compter les véhicules qui franchissent une ligne sur une vidéo de circulation, avec leur type
(voiture, bus, poids lourd). Une même voiture reste visible sur des dizaines d'images : le point difficile est de la
compter une seule fois.

## Décision

On détecte les véhicules avec un modèle YOLO pré-entraîné (Ultralytics, version nano `yolo26n`, classes COCO
voiture, moto, bus, camion), on les suit d'une image à l'autre avec ByteTrack, et on compte chaque identifiant une seule
fois quand sa position passe de l'autre côté de la ligne.

## Alternatives essayées

Mesures sur les mêmes 7 séquences de jour (660 passages réels) :

| Candidat | Compté | Erreur |
|---|---|---|
| C0 : soustraction de fond, comptage dans une bande | 2630 | +299 % |
| C1 : YOLO sans suivi | 2381 | +261 % |
| C2 : YOLO + ByteTrack | 644 | -2,4 % |

Sans suivi, un véhicule est compté à chaque image où il touche la ligne, donc 3 à 4 fois trop. C0 ne donne pas non plus
le type du véhicule.

## Conséquences

- Le suivi est ce qui rend le comptage utilisable. C'est le plus gros gain de tout le projet.
- On dépend d'Ultralytics (licence AGPL-3.0, acceptable pour un projet académique) et de ses poids.
- Le modèle nano est le plus rapide mais pas le plus précis. Nous n'avons pas comparé avec le modèle small (manque de
  temps), c'est une piste.
- Les motos ne peuvent pas être évaluées avec UA-DETRAC (pas de catégorie moto).
