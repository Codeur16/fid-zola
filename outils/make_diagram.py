#!/usr/bin/env python3
"""Dessine le diagramme de classes depuis l'ontologie (rien n'est dessiné à la main)."""
import os, subprocess
from rdflib import Graph, Namespace, RDF, RDFS, OWL, URIRef
from rdflib.collection import Collection
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
o = Graph(); o.parse(os.path.join(ROOT, "ontologie", "fid_ontology.ttl"))
def short(x): return str(x).split("#")[-1]
def expand(n):
    if n is None: return []
    if isinstance(n, URIRef): return [n]
    u = o.value(n, OWL.unionOf); return [c for c in Collection(o, u)] if u else []
COL = {"Work": "#E6F1FB", "Paragraph": "#E6F1FB", "Unit": "#E6F1FB", "Passage": "#E1F5EE", "Character": "#E1F5EE", "Mark": "#FAEEDA", "MarkType": "#FAEEDA",
       "Polarity": "#FAEEDA", "DiscourseType": "#EEEDFE", "Certainty": "#EEEDFE", "Reasoning": "#FBEAF0", "Step": "#FBEAF0", "Rule": "#F1EFE8", "GuideRule": "#F1EFE8", "MinedRule": "#F1EFE8"}
classes = [c for c in o.subjects(RDF.type, OWL.Class) if isinstance(c, URIRef) and short(c) in COL]
L = ['digraph fid {', ' rankdir=LR; fontname="Helvetica"; node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11]; edge [fontname="Helvetica", fontsize=9];']
for c in sorted(classes): L.append(f' {short(c)} [label="{short(c)}", fillcolor="{COL[short(c)]}"];')
seen = set()
for p in o.subjects(RDF.type, OWL.ObjectProperty):
    if short(p) in ("hasParagraph", "hasUnit", "hasPassage"): continue   # inverses : on ne dessine qu'un sens
    for d in expand(o.value(p, RDFS.domain)):
        for r in expand(o.value(p, RDFS.range)):
            if short(d) in COL and short(r) in COL and (d, p, r) not in seen:
                seen.add((d, p, r)); L.append(f' {short(d)} -> {short(r)} [label="{short(p)}"];')
for c in ("GuideRule", "MinedRule"): L.append(f' {c} -> Rule [arrowhead=empty, label="subClassOf", style=dashed];')
L.append("}")
d = os.path.join(ROOT, "diagramme"); os.makedirs(d, exist_ok=True)
open(os.path.join(d, "fid_classes.dot"), "w").write("\n".join(L))
for fmt in ("png", "svg"): subprocess.run(["dot", f"-T{fmt}", "-Gdpi=130", os.path.join(d, "fid_classes.dot"), "-o", os.path.join(d, f"fid_classes.{fmt}")], check=True)
print("diagramme écrit :", len(classes), "classes,", len(seen), "relations")
