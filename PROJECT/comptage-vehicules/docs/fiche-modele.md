# Fiche modèle : comptage de véhicules (YOLO fine-tuné)

Version 1.0, décembre 2026. Projet du module « Développement et déploiement d'applications intelligentes » (EMSI).
Groupe : Douaa Ahmito, Mohamed Nacer Jouraai, Yassir Ouahla.

## Ce que fait le modèle

Le modèle détecte les voitures, motos, bus et camions dans une image. L'application le combine avec un suivi
(ByteTrack) et une ligne virtuelle pour compter les véhicules qui la franchissent, par type : voiture, bus, poids lourd
(et utilitaires). Le fichier est `models/comptage-yolo.pt`.

## Origine

- Point de départ : `yolo26n` (Ultralytics), modèle nano pré-entraîné sur COCO, licence AGPL-3.0.
- Fine-tuning sur des images du jeu de données UA-DETRAC (Wen et al., CVIU 2020), seulement les 16 séquences de réglage.
  Les 84 autres séquences, dont les 14 séquences de test, ne servent pas à l'entraînement.
- Les classes gardent les numéros COCO : voiture (2, avec les camionnettes), bus (5), poids lourd (7, annotation « autres »).
  Les motos ne sont pas annotées dans UA-DETRAC.

## Réglages d'entraînement

| Élément | Valeur |
|---|---|
| Préparation | `python -m comptage.run exportyolo`, une image sur N de chaque séquence de réglage (N = 5 par défaut) |
| Séquences d'entraînement / de validation | 12 / 4 (une séquence de réglage sur quatre pour la validation) |
| Zones ignorées des annotations | cachées en gris dans les images |
| Taille d'image | 640 |
| Entraînement | Google Colab, GPU, 25 époques au plus, 10 premières couches gelées, arrêt si pas d'amélioration pendant 8 époques |
| Résultat | meilleur modèle sur la validation (`best.pt`), copié dans `models/comptage-yolo.pt` |

Seuils utilisés pour compter : confiance 0,35, IoU 0,5, vote sur le type le long de la trajectoire (voir ADR 0003).

## Usage prévu

- Compter des véhicules sur des vidéos de routes urbaines, filmées par une caméra fixe, en hauteur, avec un angle plongeant.
- Aider à estimer un volume de trafic. Pour un usage réel, il faut revalider sur le site concerné avant de s'y fier.

## Hors usage

Lecture de plaques, détection d'infractions, vitesse, identification de personnes, caméras mobiles. Le modèle n'a pas
été conçu ni évalué pour cela.

## Évaluation

Données : 14 séquences de test d'UA-DETRAC (une séquence non utilisée pour le réglage sur six), avec les mêmes lignes
pour tous les candidats. Le comptage de référence applique la ligne aux trajectoires annotées.

Jour (7 séquences, 660 passages réels) :

| Candidat | Compté | Erreur | Rappel | Précision |
|---|---|---|---|---|
| C0 : soustraction de fond | 2630 | +299 % | 0,995 | 0,250 |
| C1 : YOLO sans suivi | 2381 | +261 % | 0,997 | 0,276 |
| C2 : YOLO + ByteTrack | 644 | -2,4 % | 0,959 | 0,983 |
| C3 : C2 + seuils réglés | 635 | -3,8 % | 0,944 | 0,981 |
| C4 : modèle fine-tuné | 659 | -0,2 % | 0,991 | 0,992 |

Par condition, pour C4 (réel / compté, erreur, rappel, précision) :

| Condition | Séquences | Réel / compté | Erreur | Rappel | Précision |
|---|---|---|---|---|---|
| Nuageux | 4 | 536 / 535 | 0,2 % | 0,991 | 0,993 |
| Ensoleillé | 3 | 124 / 124 | 0,0 % | 0,992 | 0,992 |
| Pluie | 3 | 171 / 186 | 8,8 % | 0,918 | 0,844 |
| Nuit | 4 | 257 / 203 | 21,0 % | 0,778 | 0,985 |

Par type de véhicule, de jour (réel / compté) :

| Type | C2 | C3 | C4 |
|---|---|---|---|
| Voiture | 649 / 626 | 649 / 617 | 649 / 651 |
| Bus | 8 / 11 | 8 / 11 | 8 / 8 |
| Poids lourd | 3 / 7 | 3 / 7 | 3 / 0 |

## Limites connues

- La nuit, l'erreur est de 21 %. Deux séquences posent surtout problème : MVI_40991 (11 comptés pour 27 réels) et
  MVI_40752 (143 pour 180). Les autres séquences de nuit sont bonnes.
- Sous la pluie, le modèle compte quelques faux véhicules (précision 0,84), probablement à cause des reflets sur la route.
- Trois poids lourds et huit bus seulement dans les séquences de jour : l'erreur par type n'est pas fiable. C4 n'a
  compté aucun des trois poids lourds.
- Réglage et test sont séparés par séquence, pas par caméra. Le résultat de C4 est donc probablement un peu optimiste.
- Le modèle a vu seulement 16 séquences d'un seul jeu de données. Il peut mal marcher sur d'autres caméras, d'autres routes,
  d'autres types de véhicules (triporteurs, charrettes).
- Les motos ne sont pas évaluées.
- Vitesse : sur un processeur, dans Docker, quatre mesures sur la même vidéo de 300 images (960 x 540) ont donné de 14 à 23 images par seconde (environ 18 en moyenne). Une mesure plus ancienne, avec le modèle pré-entraîné et un PC plus chargé, était de 5. La vitesse dépend donc beaucoup de la charge de la machine : le critère de 15 images par seconde est atteint en moyenne, pas à chaque fois.

## Données et vie privée

UA-DETRAC n'a pas de licence précise et demande de citer l'article. Il n'est pas dans le dépôt. Ses images peuvent
contenir des plaques ou des visages. Dans l'application, la vidéo envoyée est supprimée après l'analyse : seuls
les comptages sont gardés.

## Entretien

Pour refaire le modèle : `exportyolo`, entraînement sur Colab, puis remplacer `models/comptage-yolo.pt` et relancer
`evaluate`. Un nouveau modèle ne doit remplacer l'actuel que s'il fait mieux sur les séquences de test.
