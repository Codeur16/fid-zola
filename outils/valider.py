#!/usr/bin/env python3
"""Contrôles du KG : SHACL, cohérence OWL (HermiT) du KG + ontologie, absence de provenance, déterminisme, questions de contrôle."""
import sys, os, re, hashlib, subprocess, tempfile
from rdflib import Graph, Namespace, RDF, RDFS, URIRef, Literal
from pyshacl import validate
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FID = Namespace("https://w3id.org/fid-zola/ontology#")
KGF = os.environ.get("FID_KG") or os.path.join(ROOT, "kg", "fid_kg.nt")   # FID_KG : valider un autre graphe
KGDIR = os.path.dirname(os.path.abspath(KGF)); LIENS = ["--liens", os.environ["FID_LIENS"]] if os.environ.get("FID_LIENS") else []
kg = Graph(); kg.parse(KGF, format="nt")
sh = Graph(); sh.parse(os.path.join(ROOT, "ontologie", "fid_shapes.ttl"))
ok, rep, txt = validate(kg, shacl_graph=sh, inference="rdfs", advanced=True)
print("SHACL :", "conforme" if ok else "NON CONFORME")
if not ok: print(txt[:3000])
open(os.path.join(KGDIR, "rapport_shacl.txt"), "w", encoding="utf-8").write(txt)
# HermiT sur ontologie + données
try:
    from owlready2 import World, sync_reasoner_hermit
    tmp = tempfile.mktemp(suffix=".owl"); kg.serialize(tmp, format="xml"); w = World(); onto = w.get_ontology("file://" + tmp).load()
    with onto: sync_reasoner_hermit(w, infer_property_values=False, debug=0)
    inc = list(w.inconsistent_classes()); print("HermiT (ontologie + données) :", "cohérent" if not inc else f"INCOHÉRENT {inc}")
    # les classes définies (FIDParagraph, FIDUnit, FIDPassage) doivent redonner exactement ce que disent les données
    ns = onto.get_namespace("https://w3id.org/fid-zola/ontology#")
    inferred = {i.iri for i in ns.FIDParagraph.instances()}
    stored = {str(s) for s in kg.subjects(FID.containsFID, Literal(True))}
    print("Classe définie FIDParagraph = paragraphes avec containsFID=true :", "identique" if inferred == stored else f"DIFFÉRENT ({len(inferred)} vs {len(stored)})", f"({len(inferred)} paragraphes)")
    fu = {i.iri for i in ns.FIDUnit.instances()}; fu_s = {str(s) for s in kg.subjects(FID.discourseType, FID.FreeIndirectDiscourse) if (s, RDF.type, FID.Unit) in kg}
    print("Classe définie FIDUnit = propositions typées DIL :", "identique" if fu == fu_s else f"DIFFÉRENT ({len(fu)} vs {len(fu_s)})", f"({len(fu)} propositions)")
except Exception as e: print("HermiT : erreur", repr(e)[:200])
# aucune provenance d'annotation dans le KG
bad = re.compile(r"annotator|annotationDate|hasStatus|provenance|prov#|rulebook", re.I)
found = sorted({str(x) for s, p, o in kg for x in (s, p, o) if isinstance(x, URIRef) and bad.search(str(x))})
print("Termes d'annotation/provenance dans le KG :", found or "aucun")
Q = {"Paragraphes": "SELECT (COUNT(*) AS ?n) WHERE { ?x a fid:Paragraph }", "Propositions": "SELECT (COUNT(*) AS ?n) WHERE { ?x a fid:Unit }",
     "Propositions de DIL": "SELECT (COUNT(*) AS ?n) WHERE { ?x a fid:Unit ; fid:discourseType fid:FreeIndirectDiscourse }",
     "Passages": "SELECT (COUNT(*) AS ?n) WHERE { ?x a fid:Passage }", "Marques": "SELECT (COUNT(*) AS ?n) WHERE { ?x a fid:Mark }",
     "Personnages": "SELECT (COUNT(*) AS ?n) WHERE { ?x a fid:Character }", "Raisonnements": "SELECT (COUNT(*) AS ?n) WHERE { ?x a fid:Reasoning }",
     "Paragraphes avec DIL": "SELECT (COUNT(*) AS ?n) WHERE { ?x fid:containsFID true }"}
for k, q in Q.items(): print(f"  {k:22s}", next(iter(kg.query(q, initNs={'fid': FID})))[0])
# déterminisme : on repeuple dans un dossier temporaire à partir des mêmes annotations et on compare les empreintes
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "donnees_fusion_358", "annotations_pour_peuplement.json")
h1 = hashlib.sha256(open(KGF, "rb").read()).hexdigest()
tmpd = tempfile.mkdtemp()
subprocess.run([sys.executable, os.path.join(ROOT, "populate.py"), src, "-o", tmpd] + LIENS, capture_output=True)
h2 = hashlib.sha256(open(os.path.join(tmpd, "fid_kg.nt"), "rb").read()).hexdigest()
print("Déterminisme (repeuplement depuis", os.path.basename(src) + ") :", "identique" if h1 == h2 else "DIFFÉRENT", h1[:12])
