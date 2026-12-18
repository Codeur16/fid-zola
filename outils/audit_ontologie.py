#!/usr/bin/env python3
"""Audit de l'ontologie : tout ce qu'on peut vérifier mécaniquement sans juger le contenu littéraire.
Sortie 1 si un contrôle échoue."""
import os, re, sys, subprocess, tempfile
from rdflib import Graph, Namespace, RDF, RDFS, OWL, URIRef
from rdflib.namespace import SKOS, DCTERMS
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FID = Namespace("https://w3id.org/fid-zola/ontology#")
o = Graph(); o.parse(os.path.join(ROOT, "ontologie", "fid_ontology.ttl"))
sh = Graph(); sh.parse(os.path.join(ROOT, "ontologie", "fid_shapes.ttl"))
res = []
def check(name, ok, detail=""): res.append(ok); print(("  OK   " if ok else "  ÉCHEC"), name, detail)
terms = {s for s in set(o.subjects()) if isinstance(s, URIRef) and str(s).startswith(str(FID))}
check("termes déclarés", len(terms) > 0, f"({len(terms)} termes dans le namespace)")
# 1. tout terme employé (ontologie, shapes, populate.py, requêtes) est déclaré
def used_in_text(path): return set(re.findall(r"fid:([A-Za-z0-9_]+)", open(path, encoding="utf-8").read()))
declared = {str(t).split("#")[-1] for t in terms}
for f in ["populate.py", "requetes/questions.rq", "ontologie/fid_shapes.ttl"]:
    miss = sorted(used_in_text(os.path.join(ROOT, f)) - declared)
    check(f"termes de {f} tous déclarés", not miss, miss if miss else "")
# 2. étiquettes en anglais et en français, définitions
def langs(t, p): return {l.language for l in o.objects(t, p)}
no_en = [str(t).split("#")[-1] for t in terms if "en" not in langs(t, RDFS.label)]
no_fr = [str(t).split("#")[-1] for t in terms if "fr" not in langs(t, RDFS.label)]
check("chaque terme a un label EN", not no_en, no_en); check("chaque terme a un label FR", not no_fr, no_fr)
need_def = [t for t in terms if (t, RDF.type, OWL.Class) in o or (t, RDF.type, SKOS.Concept) in o or (t, RDF.type, OWL.ObjectProperty) in o]
nd = [str(t).split("#")[-1] for t in need_def if not ({"en", "fr"} <= langs(t, SKOS.definition))]
check("classes, concepts et propriétés d'objet définis en EN et FR", not nd, nd)
# 3. propriétés : domaine et portée
props = set(o.subjects(RDF.type, OWL.ObjectProperty)) | set(o.subjects(RDF.type, OWL.DatatypeProperty))
bad = [str(p).split("#")[-1] for p in props if not o.value(p, RDFS.domain) or not o.value(p, RDFS.range)]
check("toute propriété a un domaine et une portée", not bad, bad)
# 4. métadonnées
ont = next(o.subjects(RDF.type, OWL.Ontology))
for p, n in [(DCTERMS.title, "titre"), (DCTERMS.description, "description"), (DCTERMS.creator, "créateur"), (DCTERMS.license, "licence"),
             (OWL.versionIRI, "versionIRI"), (OWL.versionInfo, "versionInfo"), (DCTERMS.modified, "date de modification")]:
    check(f"métadonnée : {n}", o.value(ont, p) is not None)
check("licence = CC BY 4.0", str(o.value(ont, DCTERMS.license)) == "https://creativecommons.org/licenses/by/4.0/")
# 5. identifiants : namespace persistant, aucun namespace temporaire
txt = open(os.path.join(ROOT, "ontologie", "fid_ontology.ttl"), encoding="utf-8").read()
check("namespace persistant (w3id.org), aucun semanticweb.org", "w3id.org/fid-zola" in txt and "semanticweb.org" not in txt)
# 6. aucune trace d'annotation / provenance dans le vocabulaire
bad_words = re.compile(r"annotator|annotation(Date|Status)|hasStatus|provenance|prov#|confidence_level|rulebook", re.I)
names = [str(t).split("#")[-1] for t in terms]
check("aucun terme d'annotation ou de provenance", not [n for n in names if bad_words.search(n)])
# 7. références orphelines dans les textes (R5, G1…)
orph = sorted(set(re.findall(r"\((?:R|G|D)\d\)", txt)))
check("aucun renvoi à une règle ou un geste non défini", not orph, orph)
# 8. listes fermées : le nombre de membres annoncé est le bon
for cls, n in [("DiscourseType", 4), ("Certainty", 2), ("Polarity", 3), ("MarkType", 20)]:
    members = {s for s in o.subjects(RDF.type, FID[cls]) if isinstance(s, URIRef)}
    check(f"liste fermée {cls} : {n} membres", len(members) == n, f"({len(members)})")
check("20 types de marques, chacun avec une polarité", all(o.value(m, FID.polarity) for m in o.subjects(RDF.type, FID.MarkType) if isinstance(m, URIRef)))
# 9. cohérence OWL (HermiT) de l'ontologie seule
try:
    from owlready2 import World, sync_reasoner_hermit
    tmp = tempfile.mktemp(suffix=".owl"); o.serialize(tmp, format="xml"); w = World(); onto = w.get_ontology("file://" + tmp).load()
    with onto: sync_reasoner_hermit(w, infer_property_values=False, debug=0)
    inc = list(w.inconsistent_classes()); check("HermiT : ontologie cohérente, aucune classe insatisfiable", not inc, inc if inc else "")
except Exception as e: check("HermiT", False, repr(e)[:150])
print(f"\n{sum(res)}/{len(res)} contrôles réussis"); sys.exit(0 if all(res) else 1)
