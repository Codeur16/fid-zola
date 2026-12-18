# Chaîne complète, de l'ontologie au dataset. Chaque étape est déterministe : mêmes entrées → mêmes fichiers.
PY = python3
# Les règles du guide (regles/regles_guide.*) et les règles AMIE (regles/regles_fouillees.ttl) sont fournies déjà calculées ; elles sont fusionnées par populate.py.
# Rejouer AMIE (outils/fouiller_regles.py) demande le jar AMIE 3 (CC BY 4.0, non redistribué) et Java ; voir regles/LISEZ-MOI.md.
all: ontologie kg banque kg controles dataset
ontologie:
	$(PY) outils/build_ontology.py && $(PY) outils/audit_ontologie.py
banque:
	$(PY) outils/fouiller_banque.py kg/fid_kg.nt regles/banque --split dataset/index.csv
kg:
	$(PY) populate.py donnees_fusion_358/annotations_pour_peuplement.json
controles:
	$(PY) outils/valider.py && $(PY) tests/test_banque.py && $(PY) tests/test_mutations.py && $(PY) tests/test_questions.py && $(PY) tests/test_ancrage.py
dataset:
	$(PY) outils/construire_dataset.py && $(PY) tests/test_dataset.py
.PHONY: all ontologie banque kg controles dataset
