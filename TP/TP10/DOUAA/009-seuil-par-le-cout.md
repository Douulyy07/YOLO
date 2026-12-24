# ADR 009 : choisir le seuil d'alerte par le coût

Date : 24/12/2026 · Auteurs : Douaa Ahmito

## Contexte
Le chef d'atelier trouve qu'il y a trop de pannes imprévues. Une panne ratée coûte 10 000 DH (arrêt, réparation en urgence), une fausse alerte coûte 1 500 DH (un technicien qui inspecte pour rien). Jusqu'ici, le seuil était 0,3, choisi à l'œil (ADR 004). Il faut un seuil justifié par ce que coûtent les erreurs.

## Options étudiées
Mesures sur les 1000 relevés de test (`python -m maintai.evaluation`) :
1. Seuil 0,30 (l'ancien) : rappel 0,750, précision 0,622 ; 34 pannes ratées, 62 fausses alertes ; coût 433 000 DH.
2. Seuil 0,35 (le meilleur F1 = 0,683) : rappel 0,721, précision 0,649 ; 38 pannes ratées, 53 fausses alertes ; coût 459 500 DH. Le F1 compte une panne ratée et une fausse alerte comme si elles coûtaient pareil.
3. Seuil 0,15 (le moins cher) : rappel 0,875, précision 0,500 ; 17 pannes ratées, 119 fausses alertes ; coût 348 500 DH.

Le seuil théorique, si les probabilités sont justes, est 1 500 / (1 500 + 10 000) = 0,13 : proche du 0,15 mesuré.

## Décision
Seuil 0,15. C'est le moins cher pour l'atelier : 84 500 DH de moins que 0,3 et 111 000 DH de moins que le meilleur F1, sur 1000 relevés. Une panne ratée coûte presque 7 fois une fausse alerte, donc il vaut mieux alerter plus tôt. Le seuil est mis par défaut dans `maintai/config.py` (MAINTAI_THRESHOLD = 0,15).

## Conséquences
- Pour l'atelier : 238 alertes pour 1000 relevés au lieu de 164 (environ 45 % de plus), mais 17 pannes ratées au lieu de 34, soit deux fois moins.
- Une alerte sur deux est une fausse alerte : l'équipe doit avoir le temps d'inspecter.
- Le test `test_qualite_minimale_au_seuil_choisi` (rappel au moins 0,85, précision au moins 0,45) garde ce niveau dans la CI.
- À surveiller : si les coûts changent, ou si le modèle est réentraîné sur de nouvelles données, relancer `python -m maintai.evaluation` et revoir le seuil.
