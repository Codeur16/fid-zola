#!/usr/bin/env python3
"""Tests de mutation : on part d'un mini-KG valide, on y injecte UNE erreur à la fois, et SHACL doit la refuser.
Un contrôle qui ne détecte pas d'erreur injectée ne prouve rien ; ce test mesure donc la force des shapes.
Usage : python3 tests/test_mutations.py   (code de sortie 1 si une erreur injectée passe)"""
import os, sys, json
from rdflib import Graph, Namespace, RDF, RDFS, Literal, URIRef, XSD
from pyshacl import validate
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import populate as P
F = P.FID; B = P.B
onto = Graph(); onto.parse(os.path.join(ROOT, "ontologie", "fid_ontology.ttl"))
shapes = Graph(); shapes.parse(os.path.join(ROOT, "ontologie", "fid_shapes.ttl"))

def item(pid, text, labels, intro=None, marks=(), speaker="Gervaise", reasoning="Étape un\nÉtape deux"):
    import re
    units = []; pos = 0
    for k, m in enumerate(re.finditer(r"[^.!?]+[.!?]", text)):
        units.append({"unit": k, "start": m.start() if text[m.start()] != " " else m.start() + 1, "end": m.end(), "text": text[m.start():m.end()].strip()})
    for u in units: u["start"] = text.index(u["text"], u["start"]); u["end"] = u["start"] + len(u["text"])
    return {"paragraph_id": pid, "work": "T", "work_title": "Test", "paragraph_text": text, "units": units,
            "annotation": {"unit_labels": [{"unit": i, "label": l} for i, l in enumerate(labels)], "dil_speaker": speaker,
                           "justification": {"introducer_unit": intro, "marks": [{"unit": u, "mark_type": t, "form": f} for u, t, f in marks], "reasoning": reasoning}}}

items = [
  item("T_P1", "Elle se disait. Oh ! Quel malheur. Il pleuvait. Fin du jour.", ["NARRATION", "DIL", "DIL", "DIL", "NARRATION"], intro=0,
       marks=[(0, "SpeechOrThoughtVerb", "se disait"), (1, "Interjection", "Oh"), (2, "Exclamation", "Quel malheur")],
       reasoning="“Oh ! Quel malheur.” : l’interjection et l’exclamation\nÉtape deux"),
  item("T_P2", "Il dit ceci. Il partit. Puis rien.", ["DIRECT", "NARRATION", "NARRATION"], marks=[(0, "QuoteOrDash", "dit")], speaker=""),
]
errs = []; base = P.populate(items, errs); assert not errs, errs
base.add((URIRef(B + 'passage/T_P1/1'), F.showsMarkType, F.ThirdPerson))   # fait de type général, valide
# règles (données de test uniquement)
R1 = URIRef(B + "rule/test1"); R2 = URIRef(B + "rule/test2")
base.add((R1, RDF.type, F.GuideRule)); base.add((R1, F.ruleText, Literal("test rule"))); base.add((R1, F.concludes, F.FreeIndirectDiscourse)); base.add((R1, F.requiresMarkType, F.Interjection))
base.add((R2, RDF.type, F.MinedRule)); base.add((R2, F.ruleText, Literal("mined"))); base.add((R2, F.concludes, F.FreeIndirectDiscourse)); base.add((R2, F.requiresMarkType, F.Exclamation))
for p, v in ((F.support, Literal(5, datatype=XSD.nonNegativeInteger)), (F.headCoverage, Literal("0.4", datatype=XSD.decimal)), (F.confidence, Literal("0.9", datatype=XSD.decimal))): base.add((R2, p, v))
for t in onto: base.add(t)

def run(g): return validate(g, shacl_graph=shapes, inference="rdfs", advanced=True)
def ok(g): return run(g)[0]
def clone(): g = Graph(); [g.add(t) for t in base]; return g
def u(pid, k): return URIRef(f"{B}unit/{pid}/{k}")
def ps(pid, k): return URIRef(f"{B}passage/{pid}/{k}")
P1 = URIRef(B + "paragraph/T_P1"); P2 = URIRef(B + "paragraph/T_P2")
def setv(g, s, p, v): g.remove((s, p, None)); g.add((s, p, v))
def I(x): return Literal(x, datatype=XSD.integer)
mk = next(m for m in base.subjects(RDF.type, F.Mark) if str(base.value(m, F.form)) == "Oh")
mk_far = next(m for m in base.subjects(RDF.type, F.Mark) if str(base.value(m, F.form)) == "se disait")  # marque de l'introducteur
M = {}
EXP = {"showsMarkType vers autre chose qu'un type de marque": "Less than 1 values on", "texte d'une proposition ≠ tranche du paragraphe": "text of a unit must be the slice", "empreinte SHA-256 fausse": "SHA-256 digest does not match", "forme d'une marque ≠ tranche du texte": "form of a mark must be the slice", "proposition qui dépasse la fin du paragraphe": "beyond the end of the paragraph", "deux propositions qui se chevauchent": "units of the same paragraph overlap", "deux propositions de même rang": "same rank", "rang manquant (0,1,3,…)": "contiguous from 0", "rangs en désaccord avec l'ordre du texte": "Rank order must follow text order", "proposition de DIL sans certitude": "unit must have a certainty", "certitude sur une proposition qui n'est pas du DIL": "only stated for free indirect discourse", "passage qui couvre une proposition d'un autre paragraphe": "unit of another paragraph", "certitude du passage ≠ celle de ses propositions": "certainty of its passage", "type de discours du passage ≠ celui de ses propositions": "discourse type of its passage", "passage : charStart ≠ début de sa première proposition": "charStart of a passage", "passage : charEnd ≠ fin de sa dernière proposition": "charEnd of a passage", "passage non consécutif (proposition du milieu retirée)": "must be consecutive", "passage appuyé sur une marque hors de ses propositions": "mark of a passage must lie", "introducteur d'un autre paragraphe": "introducing unit must be in the same paragraph", "introducteur situé après le passage": "introducing unit must be in the same paragraph", "deux passages couvrent la même proposition": "Two passages cover the same unit", "deux passages de même rang": "", "rang de passage manquant": "Passage ranks must be contiguous", "passage dont le type est le récit": "never narration", "containsFID=false alors qu'une proposition est du DIL": "containsFID must be true exactly", "containsFID absent alors qu'une proposition est du DIL": "containsFID must be true exactly", "containsFID=true sans proposition de DIL": "containsFID must be true exactly", "hasUnit sans inParagraph correspondant": "hasUnit and fid:inParagraph disagree", "hasPassage sans passageIn correspondant": "hasPassage and fid:passageIn disagree", "proposition de récit couverte par un passage": "narration unit must not be covered", "proposition de discours direct non couverte par un passage": "must be covered by a passage", "personnage sur un passage qui n'est pas du DIL": "Only a free indirect discourse passage has a speaker", "marque hors de sa proposition": "lie entirely within its unit", "type de marque inconnu": "", "proposition avec un type de discours hors liste": "", "étapes du raisonnement : rang manquant": "Step ranks must be contiguous", "étapes du raisonnement : rang en double": "Step ranks must be contiguous", "raisonnement sans étape": "", "règle : un type de marque à la fois exigé et exclu": "both required and excluded", "règle sans conclusion": "", "règle fouillée : confiance hors de [0,1]": "", "règle fouillée : support manquant": "", "règle : certitude conclue pour un autre type que le DIL": "only concluded together with free indirect discourse", "étape : charStart sans charEnd": "states charStart and charEnd together", "étape : texte cité hors du paragraphe": "must lie within the paragraph the reasoning explains", "étape : proposition d'un autre paragraphe": "must belong to the paragraph the reasoning explains", "étape : proposition qui ne recouvre pas le texte cité": "must overlap the text the step quotes", "étape : proposition recouverte mais non listée": "must be listed as a unit the step is about", "étape : marque citée d'un autre paragraphe": "A mark a step cites must belong to the paragraph", "étape : marque citée dans une proposition non retenue": "must lie in a unit the step is about", "étape : marque citée hors du texte cité": "must lie within the text the step quotes", "étape : evokesMarkType vers autre chose qu'un type de marque": "Less than 1 values on"}
def m(name):
    def d(f): M[name] = f; return f
    return d
m("showsMarkType vers autre chose qu'un type de marque")(lambda g: g.add((ps("T_P1", 1), F.showsMarkType, F.Certain)))
m("texte d'une proposition ≠ tranche du paragraphe")(lambda g: setv(g, u("T_P1", 1), F.text, Literal("XXX")))
m("empreinte SHA-256 fausse")(lambda g: setv(g, P1, F.sha256, Literal("0" * 64)))
m("forme d'une marque ≠ tranche du texte")(lambda g: setv(g, mk, F.form, Literal("zzz")))
m("proposition qui dépasse la fin du paragraphe")(lambda g: setv(g, u("T_P1", 4), F.charEnd, I(9999)))
m("deux propositions qui se chevauchent")(lambda g: setv(g, u("T_P1", 2), F.charStart, I(int(g.value(u("T_P1", 1), F.charStart)) + 1)))
m("deux propositions de même rang")(lambda g: setv(g, u("T_P1", 2), F.rank, I(1)))
m("rang manquant (0,1,3,…)")(lambda g: setv(g, u("T_P1", 4), F.rank, I(9)))
def swap(g):
    setv(g, u("T_P1", 0), F.rank, I(1)); setv(g, u("T_P1", 1), F.rank, I(0))
m("rangs en désaccord avec l'ordre du texte")(swap)
m("proposition de DIL sans certitude")(lambda g: g.remove((u("T_P1", 1), F.certainty, None)))
m("certitude sur une proposition qui n'est pas du DIL")(lambda g: g.add((u("T_P2", 0), F.certainty, F.Certain)))
m("passage qui couvre une proposition d'un autre paragraphe")(lambda g: g.add((ps("T_P1", 1), F.coversUnit, u("T_P2", 0))))
m("certitude du passage ≠ celle de ses propositions")(lambda g: setv(g, ps("T_P1", 1), F.certainty, F.Ambiguous))
m("type de discours du passage ≠ celui de ses propositions")(lambda g: setv(g, ps("T_P1", 1), F.discourseType, F.DirectDiscourse))
m("passage : charStart ≠ début de sa première proposition")(lambda g: setv(g, ps("T_P1", 1), F.charStart, I(0)))
m("passage : charEnd ≠ fin de sa dernière proposition")(lambda g: setv(g, ps("T_P1", 1), F.charEnd, I(5)))
m("passage non consécutif (proposition du milieu retirée)")(lambda g: g.remove((ps("T_P1", 1), F.coversUnit, u("T_P1", 2))))
m("passage appuyé sur une marque hors de ses propositions")(lambda g: g.add((ps("T_P2", 1) if False else ps("T_P1", 1), F.hasMark, next(m_ for m_ in g.subjects(RDF.type, F.Mark) if g.value(m_, F.inUnit) == u("T_P2", 0)))))
m("introducteur d'un autre paragraphe")(lambda g: setv(g, ps("T_P1", 1), F.introducedBy, u("T_P2", 0)))
m("introducteur situé après le passage")(lambda g: setv(g, ps("T_P1", 1), F.introducedBy, u("T_P1", 4)))
m("deux passages couvrent la même proposition")(lambda g: g.add((ps("T_P2", 1), F.coversUnit, u("T_P1", 1))))
def dup_rank(g):
    n = URIRef(B + "passage/T_P1/dup"); g.add((n, RDF.type, F.Passage)); g.add((n, F.passageIn, P1)); g.add((P1, F.hasPassage, n)); g.add((n, F.rank, I(1)))
    g.add((n, F.discourseType, F.DirectDiscourse)); g.add((n, F.charStart, I(0))); g.add((n, F.charEnd, I(5))); g.add((n, F.coversUnit, u("T_P1", 0)))
m("deux passages de même rang")(dup_rank)
m("rang de passage manquant")(lambda g: setv(g, ps("T_P1", 1), F.rank, I(5)))
m("passage dont le type est le récit")(lambda g: setv(g, ps("T_P1", 1), F.discourseType, F.Narration))
m("containsFID=false alors qu'une proposition est du DIL")(lambda g: setv(g, P1, F.containsFID, Literal(False)))
m("containsFID absent alors qu'une proposition est du DIL")(lambda g: g.remove((P1, F.containsFID, None)))
m("containsFID=true sans proposition de DIL")(lambda g: setv(g, P2, F.containsFID, Literal(True)))
m("hasUnit sans inParagraph correspondant")(lambda g: g.remove((u("T_P1", 3), F.inParagraph, None)))
m("hasPassage sans passageIn correspondant")(lambda g: g.remove((ps("T_P1", 1), F.passageIn, None)))
m("proposition de récit couverte par un passage")(lambda g: g.add((ps("T_P1", 1), F.coversUnit, u("T_P1", 0))))
def uncover(g): g.remove((ps("T_P2", 1), F.coversUnit, None))
m("proposition de discours direct non couverte par un passage")(uncover)
m("personnage sur un passage qui n'est pas du DIL")(lambda g: g.add((ps("T_P2", 1), F.speaker, next(g.subjects(RDF.type, F.Character)))))
m("marque hors de sa proposition")(lambda g: setv(g, mk, F.charEnd, I(int(g.value(u("T_P1", 1), F.charEnd)) + 3)))
m("type de marque inconnu")(lambda g: setv(g, mk, F.markType, F.NotAMarkType))
m("proposition avec un type de discours hors liste")(lambda g: setv(g, u("T_P2", 1), F.discourseType, F.Ambiguous))
st = lambda k: URIRef(f"{B}reasoning/T_P1/step{k}")
m("étapes du raisonnement : rang manquant")(lambda g: setv(g, st(2), F.rank, I(5)))
m("étapes du raisonnement : rang en double")(lambda g: setv(g, st(2), F.rank, I(1)))
m("raisonnement sans étape")(lambda g: [g.remove((URIRef(B + "reasoning/T_P1"), F.hasStep, s)) for s in (st(1), st(2))])
m("règle : un type de marque à la fois exigé et exclu")(lambda g: g.add((R1, F.excludesMarkType, F.Interjection)))
m("règle sans conclusion")(lambda g: g.remove((R1, F.concludes, None)))
m("règle fouillée : confiance hors de [0,1]")(lambda g: setv(g, R2, F.confidence, Literal("1.5", datatype=XSD.decimal)))
m("règle fouillée : support manquant")(lambda g: g.remove((R2, F.support, None)))
m("règle : certitude conclue pour un autre type que le DIL")(lambda g: (setv(g, R1, F.concludes, F.DirectDiscourse), g.add((R1, F.concludesCertainty, F.Certain))))

# --- liens d'une étape vers le texte, les propositions et les marques (l'étape 1 de T_P1 cite « Oh ! Quel malheur »)
m("étape : charStart sans charEnd")(lambda g: g.remove((st(1), F.charEnd, None)))
m("étape : texte cité hors du paragraphe")(lambda g: setv(g, st(1), F.charEnd, I(9999)))
m("étape : proposition d'un autre paragraphe")(lambda g: g.add((st(1), F.aboutUnit, u("T_P2", 0))))
m("étape : proposition qui ne recouvre pas le texte cité")(lambda g: g.add((st(1), F.aboutUnit, u("T_P1", 4))))
m("étape : proposition recouverte mais non listée")(lambda g: g.remove((st(1), F.aboutUnit, u("T_P1", 2))))
m("étape : marque citée d'un autre paragraphe")(lambda g: g.add((st(1), F.citesMark, next(m_ for m_ in g.subjects(RDF.type, F.Mark) if g.value(m_, F.inUnit) == u("T_P2", 0)))))
m("étape : marque citée dans une proposition non retenue")(lambda g: g.add((st(1), F.citesMark, mk_far)))
m("étape : marque citée hors du texte cité")(lambda g: setv(g, st(1), F.charEnd, I(int(g.value(st(1), F.charStart)) + 4)))
m("étape : evokesMarkType vers autre chose qu'un type de marque")(lambda g: g.add((st(1), F.evokesMarkType, F.Certain)))

if __name__ == "__main__":
    print("contrôle : le mini-KG de départ est conforme :", ok(base)); assert ok(base)
    missed = []
    for name, f in M.items():
        g = clone(); f(g); conforms, _, txt = run(g)
        exp = EXP.get(name, "")
        wrong = (not conforms) and exp and exp not in txt   # détecté, mais pas par la contrainte prévue
        if conforms or wrong: missed.append(name)
        print(("  PASSE (non détecté)   " if conforms else ("  DÉTECTÉ MAIS PAS PAR LA BONNE CONTRAINTE " if wrong else "  détecté               ")), name)
    n = len(M); print(f"\nbilan : {n - len(missed)}/{n} erreurs injectées détectées")
    sys.exit(1 if missed else 0)
