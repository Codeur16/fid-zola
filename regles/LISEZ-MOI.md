# Règles fixes de détection du DIL

`regles_guide.ttl` (fid:GuideRule, fusionné dans le KG par `populate.py`) · `regles_guide.json` (même contenu, pour le générateur de raisonnements) · `correspondance_regles_expertes.csv` (chaque règle de l'expert → règle fixe, ou « hors noyau »).

**Origine.** L'expert a écrit 141 règles distinctes en langage simple dans son document (une par exemple, 3 copies identiques). Elles sont rassemblées en **15 règles générales** exprimées avec les 20 types de marques de l'ontologie : types exigés, types exclus, conclusion (DIL, avec « ambigu » pour les règles qui disent « peut / possible »).

| Famille | Règles | Idée |
|---|---|---|
| cadre | G01–G04 | verbe de parole/pensée + deux-points ; verbe de parole qui résume ; deux-points seuls ; verbe d'attitude |
| sans introducteur | G05–G09, G11 | interjection, exclamation, question, raisonnement au conditionnel, temps transposés seuls, incise |
| voix du personnage | G12–G15 | lexique familier, connecteur argumentatif, « on », déictique du personnage |
| ambiguïté | G16 | pas de marque d'oralité, d'interrogation ni d'exclamation |

**Hors noyau** (non convertis en règles de détection) : 26 règles d'effets de style ou de tonalité (pathétique, ironie, oralité, hypotypose…), 10 règles de voix ou de point de vue sans prémisse formelle, 17 autres, 5 lignes qui ne sont pas des règles. Elles sont conservées dans la table de correspondance. Les effets de style ne sont pas dans l'ontologie.

**Limites.**
1. Le rattachement par motifs a été relu à la main et corrigé par une table d'exceptions ; l'expert ne l'a pas validé. Le script qui l'a construit lit les fichiers Word des experts, qui ne sont pas redistribués : il n'est pas fourni. La table CSV permet de contester le rattachement ligne par ligne.
2. Ces règles viennent des 38 exemples qui servent aussi au dataset : leur couverture sur ces exemples (31/35) n'est **pas** une performance. Une évaluation honnête demande des paragraphes qu'elles n'ont pas vus, dont des négatifs.
3. Les règles G16 (ambiguïté) et toutes les exclusions reposent sur un monde clos : une marque non notée est lue comme absente.
4. G11 exige une incise, que l'ontologie classe « contre le DIL » (polarité `AgainstFID`) alors que l'expert la voit comme introduisant le DIL : cette tension existe ; la règle est conservée telle que l'expert l'énonce.
5. Ce sont des règles de guide (`GuideRule`) ; les règles fouillées sont décrites ci-dessous.

## Règles fouillées (AMIE 3) et évaluation

`python3 outils/fouiller_regles.py kg/fid_kg.nt regles/fouille --mins 3 --minc 0.7 --ttl regles/regles_fouillees.ttl` (Java requis ; `outils/amie/amie-dev.jar` = AMIE 3, licence CC BY 4.0).
Entrée : un fait par passage (`discours` ∈ DIL, DIRECT, INDIRECT ; `a_type_de_marque` = types de marques **localisées** dans le passage). Biais AMIE `oneVar`, constantes en tête.
Sélection : support ≥ 3, confiance ≥ 0,7, gain (confiance / fréquence de la classe) > 1, et une règle plus spécifique n'est gardée que si elle est strictement plus sûre que chacune de ses sous-règles.
Sorties : `regles_fouillees.ttl` (instances `fid:MinedRule`, fusionnées dans le KG par `populate.py`), `evaluation_regles.csv` (règles fouillées et règles du guide), `fouille/` (faits donnés à AMIE, sortie brute).

**À lire avant de citer un chiffre.**
1. AMIE ne sait pas apprendre une exclusion (« tel type absent ») : les règles fouillées sont purement positives. Les exclusions restent celles du guide.
2. Les types **affirmés** pour tout le passage (`showsMarkType`, imparfait, 3e personne…) ne sont écrits que pour le DIL : les compter avantagerait le DIL. La fouille n'utilise donc que les types localisés. Cela rend les règles du guide presque muettes (elles exigent surtout des types grammaticaux, rarement localisés) : `evaluation_regles.csv` donne les deux évaluations (colonnes `fouille_aff_*` = avec types affirmés, optimistes).
3. Les passages sont ceux du KG : 267 passages experts (175 DIL, 86 direct, 6 indirect). Les paragraphes de récit pur n'ont pas de passage : la fouille sépare le DIL du discours direct ou indirect, pas du récit.
4. Les statistiques `fouille_*` sont mesurées sur les passages où les règles ont été apprises : elles sont optimistes. Une mesure hors échantillon est donnée pour la banque dans `banque/banque_bilan.json`.
5. Les règles citées dans les CoT du dataset sont refouillées sur le seul découpage train (`dataset/regles_train.csv`, ids MT01…) ; celles du KG (M01…) utilisent tous les passages experts.


## Banque de règles (fouille exhaustive) — `regles/banque/`

AMIE 3 s'arrête à ~30 règles sur ces données : 267 passages, 17 types de marques localisées, et son élagage interne (skyline, règles parfaites, exigence d'une amélioration de la confiance) écarte le reste ; il ne sait pas non plus écrire une absence. `outils/fouiller_banque.py` énumère donc **toutes** les conjonctions d'au plus 3 littéraux (« type présent » ou « type absent », monde clos sur les marques localisées, au moins un type présent) avec les définitions d'AMIE (support, confiance, couverture de tête, gain).
Réglage par défaut : support ≥ 5, confiance ≥ 0,85, gain > 1 → **912 règles** (878 DIL, 34 direct). Pour monter ou descendre : `--mins` (4 → 1 079 règles, 8 → 722), `--minc` (0,8 → 1 113 ; 0,9 → 724 à support ≥ 5), `--maxk` (4 littéraux : plusieurs milliers, quasi toutes redondantes), `--non-redondant` (ne garde que les règles plus sûres que chacune de leurs généralisations : environ 60 à 160 règles selon les seuils).
Sorties : `banque_regles.csv`, `banque_regles.ttl` (instances `fid:MinedRule` B0001…, avec `requiresMarkType` et `excludesMarkType`, fusionnées dans le KG par `populate.py`), `banque_bilan.json` (évaluation, dont hors échantillon).
Contrôles (`tests/test_banque.py`) : recomptage à la main du support et du corps de chacune des 912 règles ; les 26 règles AMIE se retrouvent avec le même support et le même corps ; déterminisme.

**À lire avant de citer ce nombre.**
1. 912 est un chiffre de **banque**, pas de connaissances indépendantes : 811 règles ont 3 littéraux et beaucoup ne diffèrent que par une absence ajoutée. Le nombre de règles utiles est celui du jeu non redondant.
2. Les absences reposent sur un monde clos : un type non noté est lu comme absent.
3. Hors échantillon (règles apprises sur les 184 passages train, évaluées sur les 54 passages test) : 31 passages couverts (57 %), précision par tir de règle 0,80, exactitude du vote (règle la plus sûre) 0,68 sur les couverts contre 0,57 pour la classe majoritaire. Test très petit : pas de conclusion fine.
4. Dans l'échantillon (267 passages) : 137 couverts, précision par tir 0,94, vote 0,88 : optimiste.
5. Dans les CoT, on ne cite que 3 règles de la banque qui soutiennent et 2 qui pointent ailleurs (jeux de types différents de ceux déjà cités), apprises sur train seul (ids BT0001…).
