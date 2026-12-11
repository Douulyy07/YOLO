# ADR 007 : taille des morceaux pour la recherche par le sens

Date : 11/12/2026 · Auteurs : Douaa Ahmito

## Contexte
Pour retrouver un passage des documents de maintenance, on les coupe en morceaux et on compare le sens de chaque morceau à la question. Il faut choisir la taille des morceaux : trop petits, la réponse est coupée en deux ; trop gros, le morceau mélange plusieurs sujets. On a mesuré le hit@1 et le hit@3 sur les 15 questions de `rag_eval/questions.jsonl`.

## Options étudiées
1. 30 mots, chevauchement 10 (118 morceaux, index en 49 s) : hit@3 = 0.80, hit@1 = 0.53. Morceaux précis, mais la réponse est souvent coupée entre deux morceaux ; c'est le moins bon hit@3, et l'index le plus long à construire.
2. 60 mots, chevauchement 15 (55 morceaux, index en 42 s) : hit@3 = 0.87, hit@1 = 0.53. Bon hit@3, mais 7 questions ratées au premier rang.
3. 150 mots, chevauchement 30 (22 morceaux, index en 34 s) : hit@3 = 0.87, hit@1 = 0.67. Même hit@3 que 60 mots, meilleur hit@1, index le plus rapide. Inconvénient : des morceaux longs, donc plus de texte à donner au LLM ensuite, et un passage moins ciblé.

## Décision
Morceaux de 150 mots avec un chevauchement de 30. C'est la meilleure option sur nos mesures : même hit@3 que 60 mots et le meilleur hit@1 (10/15 contre 8/15), ce qui compte pour donner tout de suite le bon passage au technicien. Elle retrouve aussi la question sur la vidange de la presse, ratée avec les petits morceaux.

## Conséquences
- Facilite : moins de morceaux (22), un index plus rapide à construire, et des passages qui gardent tout le contexte d'une consigne.
- Rend plus difficile : chaque morceau envoyé au LLM est plus long (plus lent, et le LLM doit trouver la bonne phrase dans un long passage).
- À surveiller : l'écart avec 60 mots est de deux questions sur 15 au premier rang, ce qui reste peu : il faut refaire la mesure avec plus de questions et quand de nouveaux documents arrivent. Il faut aussi reconstruire l'index avec `--taille 150 --chevauchement 30` à chaque changement.