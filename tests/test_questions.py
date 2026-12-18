#!/usr/bin/env python3
"""Exécute chaque question de requetes/questions.rq sur le KG de test. Une requête qui échoue ou une question sans réponse là où il en faut une fait échouer le test.
Pour Q7/Q8 (règles), on ajoute une règle de test au graphe ; le KG de test ne contient pas encore de règle réelle."""
import os, re, sys
from rdflib import Graph, Namespace, URIRef, Literal, RDF
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = Namespace("https://w3id.org/fid-zola/ontology#")
g = Graph(); g.parse(os.path.join(ROOT, "kg", "fid_kg.nt"), format="nt")
# règle de test : interjection → DIL
R = URIRef("https://w3id.org/fid-zola/data/rule/test"); g.add((R, RDF.type, F.GuideRule)); g.add((R, F.concludes, F.FreeIndirectDiscourse)); g.add((R, F.requiresMarkType, F.Interjection))
txt = open(os.path.join(ROOT, "requetes", "questions.rq"), encoding="utf-8").read()
prefix = "\n".join(l for l in txt.splitlines() if l.startswith("PREFIX"))
blocks = re.split(r"\n(?=# Q\d+\.)", "\n".join(l for l in txt.splitlines() if not l.startswith("PREFIX")))
fail = 0
for b in filter(lambda x: x.strip().startswith("# Q"), blocks):
    name = b.strip().splitlines()[0][2:60]; q = prefix + "\n" + "\n".join(l for l in b.splitlines() if not l.startswith("#"))
    try: rows = list(g.query(q))
    except Exception as e: print("  ÉCHEC", name, repr(e)[:120]); fail += 1; continue
    print(f"  OK  {len(rows):4d} ligne(s)  {name}")
    if len(rows) == 0: print("  ÉCHEC : aucune réponse"); fail += 1
print("échecs :", fail); sys.exit(1 if fail else 0)
