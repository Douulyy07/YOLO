# Compte rendu · TP8, partie 1 : un LLM dans MaintAI, et la recherche par le sens

**Groupe :** G1  ·  **Membres :** Mohamed Nacer Jouraai  ·  **Date :** 10/12/2026

---

## 1. Mise en place (dans `TP/TP8`)

```
NAME                    ID              SIZE      MODIFIED
qwen3-embedding:0.6b    ac6da0dfba84    639 MB    About an hour ago
qwen2.5:1.5b            65ec06548149    986 MB    About an hour ago
```

```
16 failed, 57 passed
```

## 2. Sprint 1 : du message du technicien à un incident vérifié

**Prédiction.** Sans : 2/5 · Avec : 5/5

Sans schéma, le modèle risque d'ajouter du texte autour du JSON ou de mal nommer les champs. Avec le schéma imposé, il ne peut écrire que ce qui respecte le formulaire.

```python
class Incident(BaseModel):
    """Le formulaire que le LLM doit remplir."""

    machine: str
    symptome: Literal["surchauffe", "vibration", "bruit", "fuite", "arret", "autre"]
    urgence: int = Field(ge=1, le=3)
    temperature_c: float | None = Field(default=None, ge=-20, le=150)


def extraire_incident(message: str, llm: LLM) -> Incident:
    consigne = (
        "Extrais l'incident de ce message de technicien. Réponds uniquement en JSON "
        f"avec les champs machine, symptome, urgence (1 à 3), temperature_c.\n\n{message}"
    )
    for _ in range(2):  # au plus deux essais
        brut = llm(consigne)
        try:
            return Incident.model_validate_json(brut)  # lit ET vérifie
        except ValidationError as err:
            consigne += f"\n\nRéponse invalide : {err.errors()[0]['msg']}. Corrige et réponds en JSON."
    raise ValueError("Le LLM n'a pas produit de JSON valide")
```

```
10 passed
```

```
> python -m maintai.llm "la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin"
{"machine": "Presse 3", "symptome": "autre", "urgence": 2, "temperature_c": 85.0}
> python -m maintai.llm "Compresseur C2 : bruit métallique au démarrage, rien d'urgent"
{"machine": "Compresseur C2", "symptome": "bruit", "urgence": 1, "temperature_c": null}
> python -m maintai.llm "fuite d'huile sous le tour T1, la flaque grandit, j'ai arrêté la machine"
{"machine": "T1", "symptome": "fuite", "urgence": 2, "temperature_c": null}
> python -m maintai.llm "convoyeur 4 à l'arrêt complet, la ligne est bloquée"
{"machine": "Convoyeur", "symptome": "arret", "urgence": 2, "temperature_c": null}
> python -m maintai.llm "pompe P7 un peu chaude (62 degrés) mais tourne normalement"
{"machine": "Pompe P7", "symptome": "autre", "urgence": 2, "temperature_c": 62.0}
```

Avec le schéma, les 5 réponses sont valides (5/5), comme prévu.

**Incident valide mais faux.**

Message : « la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin »
Réponse : `{"machine": "Presse 3", "symptome": "autre", "urgence": 2, "temperature_c": 85.0}`

Ce qui est faux : le symptôme est « autre » alors que le message parle de chauffe (surchauffe) et de vibration, deux valeurs qui existent dans la liste. Le JSON passe quand même, car « autre » est une valeur autorisée.

Il y a d'autres erreurs du même genre : le convoyeur 4 devient « Convoyeur » (le numéro est perdu) avec une urgence 2 alors que la ligne est bloquée, et la pompe P7 qui « tourne normalement » reçoit aussi une urgence 2. Pydantic vérifie seulement la forme, pas que le contenu est vrai.

## 3. Sprint 2 : chercher par le sens

**Prédiction.** 150 mots aura le meilleur hit@3 : les gros morceaux contiennent plus souvent la phrase attendue en entier. 30 mots peut faire un meilleur hit@1, parce qu'un petit morceau parle d'une seule idée, mais il risque de couper la réponse entre deux morceaux.

```python
def decouper(texte: str, taille: int = 60, chevauchement: int = 15) -> list[str]:
    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")
    mots = texte.split()
    pas = taille - chevauchement
    morceaux = []
    for debut in range(0, len(mots), pas):
        morceaux.append(" ".join(mots[debut:debut + taille]))
        if debut + taille >= len(mots):  # le dernier morceau contient la fin du texte
            break
    return morceaux


def chercher(question: str, index: Index, embed: Embedder, k: int = 3) -> list[dict]:
    q = normaliser(embed([question]))[0]          # le vecteur de la question, longueur 1
    scores = index.vecteurs @ q                    # un cosinus par morceau, d'un coup
    meilleurs = np.argsort(scores)[::-1][:k]       # du plus grand au plus petit
    return [
        {
            "source": index.morceaux[i]["source"],
            "texte": index.morceaux[i]["texte"],
            "score": round(float(scores[i]), 3),
        }
        for i in meilleurs
    ]
```

```
73 passed
```

```
> python -m maintai.rag.index
55 morceaux de 60 mots (chevauchement 15), vecteurs de 1024 nombres, 7 s
> python -m maintai.rag.index --question "Que faire si la vibration dépasse 15 mm/s ?"
0.672  procedure_vibration.md   # Procédure : vibration anormale Cette procédure s'applique à toutes l...
0.634  procedure_vibration.md   et 15 mm/s, la machine reste en service mais une inspection est progra...
0.581  procedure_vibration.md   dans le registre de maintenance. La remise en service n'est autorisée ...
> python -m maintai.rag.evaluate
hit@3 = 0.87 (13/15 questions)
> python -m maintai.rag.evaluate -k 1
hit@1 = 0.60 (9/15 questions)
> python -m maintai.rag.index --taille 30 --chevauchement 10
118 morceaux de 30 mots (chevauchement 10), vecteurs de 1024 nombres, 5 s
> python -m maintai.rag.evaluate
hit@3 = 0.80 (12/15 questions)
> python -m maintai.rag.evaluate -k 1
hit@1 = 0.53 (8/15 questions)
> python -m maintai.rag.index --taille 150 --chevauchement 30
22 morceaux de 150 mots (chevauchement 30), vecteurs de 1024 nombres, 4 s
> python -m maintai.rag.evaluate
hit@3 = 0.87 (13/15 questions)
> python -m maintai.rag.evaluate -k 1
hit@1 = 0.67 (10/15 questions)
```

| Taille, chevauchement | Morceaux | Durée de l'index (s) | hit@1 | hit@3 |
|---|---|---|---|---|
| 60, 15 | 55 | 7 | 0.60 | 0.87 |
| 30, 10 | 118 | 5 | 0.53 | 0.80 |
| 150, 30 | 22 | 4 | 0.67 | 0.87 |

Ma prédiction était à moitié juste : 150 mots a bien le meilleur hit@3 (à égalité avec 60 mots), mais il a aussi le meilleur hit@1, alors que je pensais que les petits morceaux seraient meilleurs pour le premier rang. Les morceaux de 30 mots font le moins bon score des trois, au premier rang (0.53) comme dans les trois premiers (0.80).

Une question ratée : « Tous les combien faut-il vidanger l'huile de la presse hydraulique ? », ratée avec 60 et 30 mots, trouvée avec 150 mots. La réponse attendue (« 4 000 heures ») est dans la notice de la presse, au milieu d'autres consignes d'entretien. Avec des petits morceaux, cette phrase se retrouve dans un morceau qui parle surtout d'autre chose, donc son sens est loin de la question. Avec 150 mots, le morceau contient tout le passage sur l'entretien et il remonte.

## 4. Décision : l'ADR 007

Voir `docs/adr/007-taille-des-morceaux.md`.

## 5. Questions de compréhension

1. Pour pouvoir changer de LLM sans changer le code : Ollama en service, un faux LLM dans les tests. Sinon, la CI de GitHub appellerait Ollama, qui n'existe pas sur le serveur de GitHub : les tests échoueraient (et seraient lents).
2. Non. Le test utilise un faux LLM qui répond d'abord faux puis juste. Il prouve que notre code renvoie bien l'erreur une fois, pas que le vrai modèle sait se corriger.
3. Chaque modèle range les textes dans son propre espace de nombres. Avec deux modèles différents, les vecteurs de la question et des morceaux ne seraient pas comparables : le cosinus n'aurait aucun sens.
4. Pas vraiment. Deux phrases de même sens donnent environ 0,63 et une phrase sans rapport environ 0,38 : 0,40 est proche de « sans rapport ». Il faut comparer les scores entre eux, pas les lire seuls.

## 6. Le rendu Git

Branche `tp8`, pull request vers `main`.

## 7. Ce qui reste flou

Le modèle peut donner un JSON valide mais faux, et rien dans le code ne le détecte. Je ne sais pas encore comment vérifier le contenu, à part relire.
