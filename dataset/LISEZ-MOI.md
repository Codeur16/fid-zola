# Datasets de fine-tuning : `nocot` et `cot` (plus une ablation `cot_kg`)

Tâche : détecter et localiser le discours indirect libre (DIL) dans un paragraphe découpé en propositions numérotées (numérotation à partir de 0).
Réponse attendue : `{"contains_fid": true, "fid_units": [2,3], "certainty": "certain|ambiguous", "speaker": "Gervaise"}` ; `{"contains_fid": false, "fid_units": [], "certainty": null, "speaker": null}` pour un paragraphe sans DIL.

| Dossier ou fichier | Contenu |
|---|---|
| `nocot/{train,dev,test}.jsonl` | **Dataset sans CoT.** `messages` (system, user, assistant) ; l'assistant répond le JSON seul. |
| `cot/{train,dev,test}.jsonl` | **Dataset CoT.** Mêmes questions ; l'assistant écrit un raisonnement en français dans la forme des CoT des experts, puis une ligne vide, « Answer: » et le JSON. |
| `cot_kg/{train,dev,test}.jsonl` | Ablation : raisonnement tiré **du KG seul** (Faits, Règles, Conclusion), sans texte d'expert. |
| `regles_train.csv`, `regles_train/` | Règles refouillées sur le seul découpage train : 18 règles AMIE (MT01…) et 805 règles de la banque exhaustive (BT0001…), avec les faits donnés à AMIE et sa sortie brute. |
| `index.csv` | Découpage, source, œuvre, page, réponse de l'expert, règles citées, longueur du CoT, présence d'un raisonnement expert. |
| `reference_expert.jsonl` | Réponse, raisonnement, règles et effets rédigés par l'expert, gardés en référence. |

## Comment le CoT est fait
**Attention : ces CoT ne sont pas écrits à la main.** Ils sont *assemblés par du code* ; les phrases des experts y sont reprises mot pour mot, et le reste vient du KG. Aucun modèle de langage n'a rédigé ces textes. Dans la forme, ils suivent les CoT du docx des experts.

Sections, dans cet ordre :
1. **Faits** (KG) : unités du passage, marques localisées avec leur forme dans le texte, absences affirmées (guillemets, verbe subordonnant…). Un paragraphe sans passage reçoit « aucun passage de discours rapporté ».
2. **Raisonnement (les indices, un à un)** (expert) : les étapes écrites par l'expert, numérotées, reprises sans reformulation (seule la mention « R1 et R2 s'appliquent », propre au docx, est retirée). Douze exemples DIL n'en ont pas : la section est omise.
3. **Règles appliquées** : les règles « Si… alors… » de l'expert (R1…), puis les règles du guide (G..) et les règles fouillées sur train seul (MT.., BT....) qui se déclenchent sur le paragraphe. Une règle qui contredit l'annotation est dite « pointe ailleurs », pas cachée. Pour les six négatifs dont les règles sont dans les effets, elles sont reprises de là.
4. **Effets** (expert) : tonalité, oralité, superposition des voix…
5. **Conclusion** (KG) : unités, certitude, voix du personnage ; pour un négatif, le type de réponse de l'expert.
6. **Raisonnement final** : un paragraphe en langage naturel. Les formules de liaison (« Je retiens les unités… », « Je m'appuie d'abord sur ces marques… ») et la liste des marques viennent du code ; l'explication est la phrase de réponse de l'expert, dont la formule d'ouverture (« Oui, ce passage relève du DIL. ») est retirée puisque la conclusion la dit déjà, et ses effets ; neuf exemples n'ont pas de phrase de réponse et n'ont que les formules du code.

Longueur moyenne de la réponse : `nocot` 82 caractères, `cot_kg` 561, `cot` 2 175 (maximum 3 766).

## Découpage
Seed 20261211. 358 exemples experts, par œuvre, par groupes jamais séparés (même page, ou séquence commune de 8 mots) : train 250 · dev 36 · test 72 ; positifs/négatifs : train 129/121, dev 15/21, test 31/41. Aucun passage de 8 mots n'est commun à deux découpages.
Les règles citées dans les CoT sont refouillées sur train seul : 18 règles AMIE (MT01…) et la banque exhaustive (805 règles, BT0001…, dont on ne cite au plus que 3 qui soutiennent et 2 qui pointent ailleurs, de jeux de types différents) : dev et test ne servent pas à choisir les règles.

## Ce que ces datasets ne permettent pas
1. **Aucun fine-tuning n'a été lancé.** Rien ici n'est un résultat.
2. **Dev = 36 et test = 72 exemples** : un écart de quelques points entre variantes n'est pas interprétable. Il faut répéter les graines et donner un intervalle (bootstrap) ou agrandir le test.
3. **Le CoT est construit à partir de l'annotation gold** (rationalisation a posteriori) : il décrit pourquoi l'annotation est juste, pas comment un modèle l'a trouvée. Les lignes « Vrai de tout le passage » n'existent que pour le DIL dans les annotations expertes ; elles apparaissent donc seulement dans les CoT des positifs et enseignent ce biais si le modèle les imite.
4. **Les règles du guide viennent de ces mêmes exemples** (leur couverture n'est pas une performance), et les règles MT ont été apprises sur train : elles sont plausibles sur train par construction.
5. **« Hors DIL » = hors de ce que l'expert a délimité.** Les négatifs viennent d'extraits choisis par les experts, pas d'un tirage au hasard dans le roman : un modèle peut apprendre le style de l'extrait.
6. **Deux lots aux conventions différentes.** Les exemples experts sont arrivés en deux lots (108, puis 250) : le premier localise surtout deux-points, connecteurs et verbes de parole, le second surtout exclamations, questions, interjections et incises ; la part de DIL passe de 81 % à 58 %. Un modèle entraîné sur l'ensemble peut apprendre cette différence.
7. Annotations expertes : adjudiquées, mais sans accord inter-annotateurs publié dans ce dépôt.

Reconstruire : `make dataset` (Java requis pour AMIE ; `tests/test_dataset.py` : 18 contrôles).
