#!/usr/bin/env python3
"""Tests de l'ancrage des étapes (outils/ancrer_etapes.py) : cas limites, puis cohérence sur le KG construit."""
import os, sys, re
from rdflib import Graph, Namespace, RDF
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "outils"))
from ancrer_etapes import ancrer, locate_quote, types_evoques, fragments, norm_with_map
fail = 0
def check(nom, cond):
    global fail
    print(("  OK    " if cond else "  ÉCHEC ") + nom); fail += (not cond)

P = "Elle ne travaillait plus. Non, vrai, c’était comique ! Pardon, dit-elle, on a vu. Il était là, il était là."
def _u(i, d, f): return {"unit": i, "start": P.index(d), "end": P.index(d) + len(f)}
UN = [_u(0, "Elle ne travaillait plus.", "Elle ne travaillait plus."), _u(1, "Non, vrai, c’était comique !", "Non, vrai, c’était comique !"), _u(2, "Pardon, dit-elle, on a vu.", "Pardon, dit-elle, on a vu."), _u(3, "Il était là, il était là.", "Il était là, il était là.")]
S1 = P.index("Non, vrai")
# 1. un extrait unique est retrouvé, espaces avant « ! » et apostrophes typographiques tolérés
a, b, w = locate_quote("Non, vrai, c'était comique!", P); check("extrait unique retrouvé (apostrophe, espace avant !)", w == "ok" and P[a:b].startswith("Non, vrai") and P[a:b].endswith("comique !"))
# 2. un extrait qui apparaît deux fois est refusé
a, b, w = locate_quote("il était là", P); check("extrait répété : refusé comme ambigu", a is None and "ambigu" in w)
# 3. pas de correspondance au milieu d'un mot
a, b, w = locate_quote("on", P); check("« on » ne se retrouve pas dans « Pardon »", a is not None and P[a:b] == "on")
a, b, w = locate_quote("ardon", P); check("un extrait qui commence au milieu d'un mot est refusé", a is None)
# 4. les fragments séparés par … doivent se suivre dans l'ordre
a, b, w = locate_quote("Elle … comique", P); check("fragments dans l'ordre : empan englobant", a == 0 and P[a:b].endswith("comique"))
a, b, w = locate_quote("comique … travaillait", P); check("fragments dans le désordre : refusé", a is None)
# 5. étape complète : unités, marques, types évoqués
res = ancrer("“Non, vrai, c’était comique !” : l’imparfait n’est pas celui du narrateur.", P, UN, [("m1", S1, S1 + 9), ("m2", 0, 4)])
check("étape ancrée : unité 1, marque contenue seule, type Imperfect", res["statut"] == "ancrée" and res["units"] == [1] and res["marks"] == ["m1"] and res["types"] == {"Imperfect"})
# 6. liste de mots isolés
res = ancrer("« travaillait, vu » : les temps.", P, UN, [])
check("mots isolés : unités 0 et 2, pas d'empan", res["statut"] == "ancrée (mots isolés)" and res["span"] is None and res["units"] == [0, 2])
# 7. sans extrait cité en tête : texte libre, mais les types évoqués restent relevés
res = ancrer("L'imparfait et le conditionnel transposent la pensée.", P, UN, [])
check("sans extrait : non ancrée, types relevés", res["statut"].startswith("pas d'extrait") and res["types"] == {"Imperfect", "Conditional"} and res["units"] == [])
# 8. lexique : les mots entre guillemets ne déclenchent pas de type ; « pronom on » si
check("mot cité (« question ») ignoré par le lexique", types_evoques("“question” : mot du personnage.") == set())
check("« pronom on » reconnu", "PronounOn" in types_evoques("Le pronom « on » parle au nom du groupe."))
check("verbe de parole + que : discours indirect, pas introducteur", types_evoques("un verbe de parole suivi de que") == {"SubordinatingSpeechVerb"})

# 9. cohérence sur le KG construit : le texte cité par chaque étape ancrée se retrouve dans la tranche
kgf = os.path.join(ROOT, "kg", "fid_kg.nt")
if os.path.exists(kgf):
    F = Namespace("https://w3id.org/fid-zola/ontology#"); g = Graph(); g.parse(kgf, format="nt")
    n = bad = 0; LEAD = re.compile(r"^\s*[“\"«]\s*([^”\"»“«]+?)\s*[”\"»]\s*:")
    for st in g.subjects(F.charStart, None):
        if (st, RDF.type, F.Step) not in g: continue
        n += 1; r = g.value(None, F.hasStep, st); p = g.value(r, F.explains); t = str(g.value(p, F.text)); a, b = int(g.value(st, F.charStart)), int(g.value(st, F.charEnd))
        q = LEAD.match(str(g.value(st, F.stepText)))
        sl = norm_with_map(t[a:b])[0]; pos = 0; ok = bool(q)
        for f in (fragments(q.group(1)) if q else []):
            j = sl.find(f, pos); ok = ok and j >= 0; pos = j + len(f) if j >= 0 else pos
        bad += (not ok)
    check(f"KG : {n} étapes avec empan, le texte cité se retrouve dans la tranche ({bad} écart)", n > 0 and bad == 0)
print("échecs :", fail); sys.exit(1 if fail else 0)
