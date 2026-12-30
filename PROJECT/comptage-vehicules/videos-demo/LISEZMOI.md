# Vidéos de démonstration

Les fichiers vidéo de ce dossier apparaissent dans le menu « Vidéo de démonstration » de l'interface.
Ils ne sont pas dans le dépôt GitHub : les vidéos viennent d'UA-DETRAC, dont on ne republie pas les données.

Pour les fabriquer (il faut avoir téléchargé UA-DETRAC, voir le README) :

```
python -m comptage.run demo
```

Cela crée une vidéo de 16 secondes (400 images) pour chaque condition : `jour`, `jour_dense`, `nuit`, `pluie`
et `nuit_difficile` (un cas où le comptage se trompe). Le nom du fichier garde le numéro de la séquence
(par exemple `nuit_MVI_39821.mp4`) : c'est ce qui permet à l'interface de placer la ligne toute seule.

On peut aussi y mettre ses propres vidéos (mp4, avi, mov, mkv, webm).
