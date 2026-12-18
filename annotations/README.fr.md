# Exemples annotés FID-Zola (matériel supplémentaire) — version française

*La version de référence pour la publication est `README.md` (anglais). Ce fichier en est la traduction.*

Annotations expertes du discours indirect libre (DIL, FID en anglais) dans des paragraphes de trois romans d'Émile Zola : *Germinal*, *L'Assommoir*, *La Bête humaine*. Elles sont la seule source qui peuple le graphe de connaissances FID-Zola.

Version 1.0.0, 2026-12-16. Accompagne l'ontologie et le graphe FID-Zola (article ressource, ESWC 2027).

## Contenu

| Chemin | Contenu |
|---|---|
| `examples/<œuvre>/<ID>.json` | un paragraphe annoté par fichier (358 fichiers) |
| `index.csv` | une ligne par exemple : id, ancien numéro, œuvre, page, verdict, locuteur, nombre d'unités / d'unités DIL / de marques |
| `not_converted.csv` | 4 exemples de travail non convertis, avec la raison |
| `schema/annotation.schema.json` | JSON Schema (draft 2020-12) d'un fichier d'exemple |
| `vocabulary/` | les types de marques et les étiquettes d'unités, avec définitions |
| `ANNOTATION_GUIDE.md` | définitions, verdicts, types de marques, règles G01–G16, limites connues (anglais) |
| `segmenter.json` | identifiant du segmenteur qui découpe les paragraphes en unités |
| `tools/validate_annotations.py` | schéma + contrôles de cohérence (code de sortie 0 = valide) |
| `tools/examples_to_population_input.py` | assemble les fichiers en l'unique entrée du script de peuplement du KG |
| `CHANGELOG.md` | historique |

## Chiffres

| | Germinal | L'Assommoir | La Bête humaine | Total |
|---|---|---|---|---|
| Exemples | 117 | 120 | 121 | 358 |
| DIL certain (`DIL`) | 58 | 44 | 52 | 154 |
| DIL ambigu (`DIL_AMBIGUOUS`) | 8 | 6 | 7 | 21 |
| Pas de DIL (`NO_FID`) | 51 | 70 | 62 | 183 |

Exemples `NO_FID` : `DIRECT` 13, `NARRATION` 12, `MIXED` 6, `INDIRECT` 4. Au total : 361 unités (159 étiquetées DIL), 241 marques localisées, 444 règles d'annotateur, 517 étapes de raisonnement, 55 exemples avec locuteur nommé.

## Production des fichiers

1. Les annotateurs ont rédigé chaque exemple dans un modèle Word structuré : texte, premiers et derniers mots du DIL, indices, effets, règles, raisonnement, réponse.
2. Un script du dépôt du projet (non inclus ici) a converti les documents : il a découpé chaque paragraphe en unités, **déduit les étiquettes d'unités de la délimitation et de la réponse**, et **localisé chaque marque citée par recherche de chaîne**. Ce qu'il n'a pas pu placer figure dans `conversion_notes` (21 exemples ont au moins une note) ou dans `not_converted.csv`.
3. Les données converties ont été réparties en un fichier par exemple, avec des identifiants stables (cette version).

Assembler ces fichiers, appliquer la table des personnages du projet (`liens/personnages.csv`, qui unifie la graphie des locuteurs et laisse sans locuteur celui de G-0027) puis peupler le graphe donne un fichier N-Triples identique octet pour octet (SHA-256 `729364a5c5def226…`, 35 706 triplets de données) à celui publié avec la ressource. Les commandes sont données à la section Validation.

## Protocole d'annotation

Les exemples ont été annotés par des experts du domaine dans le modèle structuré décrit plus haut. Les fichiers contiennent une annotation finale par exemple. Les identités des annotateurs, leurs versions individuelles et toute trace d'adjudication ne font volontairement pas partie de cette version, et aucune mesure d'accord inter-annotateurs n'y est publiée. Les paragraphes sont arrivés en deux lots (108 et 250 paragraphes) dont les conventions diffèrent : la part de paragraphes avec DIL est de 81 % dans le premier et de 58 % dans le second.

## Problèmes connus

- **Locuteur de G-0027** (ancien exemple 098, *Germinal*) : l'annotateur a écrit *Coupeau*, personnage de *L'Assommoir*. La valeur est conservée telle quelle, et le graphe ne crée aucun personnage pour elle.
- **Numéros de page** : ceux des annotateurs, selon l'édition utilisée (jusqu'à 883). A-0001 indique la page 872 pour *L'Assommoir*, valeur qui peut être une faute de frappe ; elle est conservée telle quelle.
- **Parties manquantes** : 12 exemples sans raisonnement écrit, 9 sans réponse écrite (la certitude vaut alors `DIL` par défaut). G-0003, G-0029 et B-0010 affirment l'absence d'un type de marque tout en le citant.
- **Non convertis** : anciens exemples 015, 031, 033, 053 (raisons dans `not_converted.csv`). Les anciens numéros 8, 20 et 28 n'ont jamais figuré dans les documents ; deux exemples n'avaient pas de numéro lisible (`legacy_number` vaut `null`).
- Les marques citées par un annotateur mais introuvables dans le texte ne sont pas conservées (9 formes), et 3 autres sont hors du passage délimité.

## Validation

```
python3 tools/validate_annotations.py        # attendu : 358 files checked, 0 problem(s)
python3 tools/examples_to_population_input.py . population_input.json
```

Pour reconstruire le graphe, lancer ces trois commandes à la racine de la notice du projet (le dossier qui contient `populate.py`) :

```
python3 annotations/tools/examples_to_population_input.py annotations population_input.json
python3 outils/appliquer_personnages.py population_input.json population_input_personnages.json
python3 populate.py population_input_personnages.json -o out/        # out/fid_kg.nt a pour SHA-256 729364a5c5def226…
```

## Licence et citation

Les annotations sont publiées sous licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Le texte des romans est dans le domaine public ; les annotations sont l'œuvre des annotateurs et des auteurs. Pour les citer, utiliser le DOI de la notice Zenodo qui contient ce matériel et les auteurs qui y figurent (Njiosseu, Njoya, Chudasama, Purohit, Vidal).

## Contact

Charles Loic Njiosseu, TIB – Leibniz Information Centre for Science and Technology, Hanovre, Allemagne.
