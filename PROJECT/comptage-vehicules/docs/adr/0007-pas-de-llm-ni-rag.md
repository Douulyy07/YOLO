# ADR 0007 : pas de LLM ni de RAG dans ce projet

Date : 27 décembre 2026. Statut : accepté.

## Contexte

Le cours présente aussi les modèles de langage et la recherche augmentée (RAG). Il faut décider s'ils ont leur place
ici.

## Décision

Nous n'en utilisons pas. Compter des véhicules sur une vidéo est un problème de vision par ordinateur : il n'y a ni texte
à comprendre ni base de documents à interroger. Ajouter un LLM n'améliorerait pas le comptage et ajouterait du coût, de la
latence et un risque de réponses inventées.

## Conséquences

- Les séances sur les LLM et le RAG ne sont pas appliquées dans ce projet, et nous le disons dans le rapport.
- Une extension possible serait de générer un résumé en langage naturel des statistiques de trafic, mais ce n'est pas
  nécessaire au besoin.
