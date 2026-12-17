# ADR 008 : réponses de l'assistant et citations

Date : 17/12/2026 · Auteurs : Jouraai Mohamed Nacer

## Contexte
L'assistant répond aux techniciens à partir des documents de l'atelier. Une réponse doit dire d'où elle vient, et l'assistant ne doit rien inventer quand les documents ne contiennent pas la réponse. Il faut choisir combien de morceaux donner au LLM (k), à partir de quel score un morceau est trop loin (SCORE_MIN), comment citer, et que faire quand rien n'est pertinent.

## Options étudiées
1. Peu de morceaux (k = 1) : consigne courte et rapide, mais l'index (séance 10) ne met le bon passage en tête que 10 fois sur 15 (hit@1 = 0.67).
2. k = 3 : le bon passage est dans les 3 premiers 13 fois sur 15 (hit@3 = 0.87), pour une consigne encore courte (3 morceaux de 150 mots).
3. Pas de seuil : le LLM est appelé même pour une question sans rapport (« la capitale du Maroc ») et peut inventer à partir de morceaux qui n'ont rien à voir.
4. Seuil élevé (0,45) : écarte plus de questions hors corpus, mais d'après le polycopié on perd 2 bonnes questions.
5. Seuil SCORE_MIN = 0,35 : juste sous la plus faible bonne question (0,415) ; il écarte les questions sans rapport sans perdre de bonne réponse.

## Décision
k = 3 morceaux, SCORE_MIN = 0,35, et des citations par nom de fichier dans un champ `sources` obligatoire du JSON (`sources: list[str]`, sans valeur par défaut). Le code garde seulement les sources qui étaient parmi les morceaux donnés, sans doublon.

Quand aucun morceau ne passe le seuil, ou que le JSON est invalide, ou qu'il ne reste aucune source valide, l'assistant répond exactement « Je ne trouve pas la réponse dans les documents. », et le LLM n'est pas appelé dans le premier cas.

Mes mesures sur 5 questions jugées à la main : 1 juste (vibration), 1 « Je ne trouve pas » correct (capitale), 1 fausse mais citée (chiffons : cuve au lieu du fût rouge), 1 abandon alors que la réponse existe (pression, 6 bar), 1 réponse à côté (durée de vie de la batterie). Les questions hors corpus et les bonnes questions ont des cosinus qui se chevauchent : le seuil écarte seulement les questions sans rapport, la règle 2 de la consigne fait le reste.

## Conséquences
- Facilite : chaque réponse montre ses documents, le technicien peut aller relire ; les questions sans rapport sont refusées vite, sans appeler le LLM.
- Rend plus difficile : une source citée ne prouve pas que la réponse est juste (chiffons, batterie). L'assistant abandonne parfois alors que la réponse est dans les documents (pression).
- À surveiller : refaire la mesure à la main quand des documents sont ajoutés, et revoir SCORE_MIN avec plus de questions. MaintAI affiche la réponse mais n'agit jamais à partir d'elle : un humain relit.
