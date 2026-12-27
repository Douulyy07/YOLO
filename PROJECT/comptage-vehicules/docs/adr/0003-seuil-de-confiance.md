# ADR 0003 : seuil de confiance du détecteur

Date : 27 décembre 2026. Statut : accepté, avec une limite.

## Contexte

Le détecteur donne un score de confiance à chaque boîte. Un seuil bas garde plus de véhicules (moins de ratés, plus de
faux), un seuil haut fait l'inverse. Pour un comptage, les deux erreurs ont le même coût : un véhicule raté et un faux
véhicule changent le total de un. On cherche donc le biais le plus proche de zéro et un rappel d'au moins 90 %
(critère A4 de l'étude), plutôt que de privilégier un seul type d'erreur.

## Décision

- Les baselines C1 et C2 gardent le seuil par défaut (confiance 0,25, IoU 0,7).
- Le candidat C3 utilise une confiance de 0,35, un IoU de 0,5 et un vote sur le type le long de la trajectoire. Ces valeurs
  avaient été choisies avec les premières lignes de comptage.
- Le candidat C4 (modèle fine-tuné) garde ces mêmes valeurs.

## Ce que les mesures disent ensuite

Avec les lignes automatiques (ADR 0002), sur les 7 séquences de jour :

| Candidat | Erreur | Rappel | Précision |
|---|---|---|---|
| C2 (confiance 0,25) | -2,4 % | 0,959 | 0,983 |
| C3 (confiance 0,35 + vote) | -3,8 % | 0,944 | 0,981 |
| C4 (confiance 0,35, fine-tuné) | -0,2 % | 0,991 | 0,992 |

Pour le modèle pré-entraîné, le seuil de 0,35 fait perdre des véhicules sans gagner en précision : le réglage ne tient
plus avec les nouvelles lignes. Il est probable que les véhicules lointains, dont les boîtes font environ 50 pixels à la
ligne, sont écartés. Nous n'avons pas vérifié cette explication.

## Conséquences

- Nous gardons 0,35 pour C4 parce que c'est ce qui a été mesuré (erreur de 0,2 %, précision de 0,99), mais nous n'avons
  pas refait de balayage de seuils avec les nouvelles lignes.
- À faire si on continue : tester plusieurs seuils (par exemple de 0,20 à 0,50) sur les séquences de réglage seulement,
  jamais sur les séquences de test.
