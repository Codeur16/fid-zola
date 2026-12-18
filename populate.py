#!/usr/bin/env python3
"""Peuple le KG à partir des annotations expertes, et de rien d'autre.

Entrée : un fichier JSON {"items": [ ... ]}. Chaque item contient le texte et son annotation :
  paragraph_id, work, work_title, paragraph_text, units[{unit,start,end,text}],
  annotation{ unit_labels[{unit,label}], dil_speaker, justification{introducer_unit, marks[{unit,mark_type,form,start?}], mark_types_shown[type,…], reasoning} }
Les autres champs (statut, confiance, commentaire, temps passé…) sont ignorés : ils ne vont pas dans le KG.
Étiquettes : NARRATION, DIRECT, INDIRECT, DIL, DIL_AMBIGUOUS (ou vide = proposition non étiquetée).

Liens Wikidata : liens/oeuvres.csv et liens/personnages.csv (statut « lie » seulement) -> owl:sameAs ; « --liens none » les désactive.
Sortie : kg/donnees.ttl (données seules), kg/fid_kg.nt (ontologie + données, triées), erreurs.csv.
Règle : rien n'est deviné. Une marque introuvable dans sa proposition est signalée dans erreurs.csv et n'entre pas dans le KG.
"""
import unicodedata, argparse, csv, hashlib, json, os, re, sys
from rdflib import Graph, Namespace, URIRef, Literal, RDF, RDFS, XSD
from rdflib.compare import to_canonical_graph
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "outils"))
from ancrer_etapes import ancrer

HERE = os.path.dirname(os.path.abspath(__file__))
FID = Namespace("https://w3id.org/fid-zola/ontology#")
B = "https://w3id.org/fid-zola/data/"
LABELS = {"NARRATION": (FID.Narration, None), "DIRECT": (FID.DirectDiscourse, None), "INDIRECT": (FID.IndirectDiscourse, None),
          "DIL": (FID.FreeIndirectDiscourse, FID.Certain), "DIL_AMBIGUOUS": (FID.FreeIndirectDiscourse, FID.Ambiguous)}
MARK_TYPES = {m["id"] for m in json.load(open(os.path.join(HERE, "outils", "vocabulaires.json"), encoding="utf-8"))["mark_types"]}

def slug(s):  # accents retirés (Étienne -> Etienne) avant de fabriquer l'URI
    s = "".join(ch for ch in unicodedata.normalize("NFKD", s.strip()) if not unicodedata.combining(ch))
    return re.sub(r"[^0-9A-Za-z]+", "_", re.sub(r"[’']", "", s)).strip("_") or "x"
def S(x): return Literal(x, datatype=XSD.string)
def I(x): return Literal(int(x), datatype=XSD.integer)
def norm(t):  # même longueur que t : minuscules, apostrophes unifiées
    return "".join((c.lower() if len(c.lower()) == 1 else c) if c not in "’ʼ`" else "'" for c in t)
def locate(text, form, lo=0):
    i = norm(text).find(norm(form), lo)
    return (i, i + len(form)) if i >= 0 and form else None

def populate(items, errors, ancrage=None):
    g = Graph(); g.bind("fid", FID)
    seen = set()
    for it in items:
        pid, text = it["paragraph_id"], it["paragraph_text"]
        a = it.get("annotation") or {}
        def err(msg): errors.append({"paragraph_id": pid, "probleme": msg})
        if pid in seen: err("paragraphe en double : ignoré"); continue
        seen.add(pid)
        units = sorted(it["units"], key=lambda u: u["unit"])
        bad = [u["unit"] for u in units if text[u["start"]:u["end"]] != u["text"]]
        if bad or [u["unit"] for u in units] != list(range(len(units))):
            err(f"propositions incohérentes avec le texte (ou non numérotées 0..n) : {bad}"); continue
        labels = {x["unit"]: x["label"] for x in a.get("unit_labels", []) if x.get("label")}
        unknown = {l for l in labels.values() if l not in LABELS}
        if unknown: err(f"étiquettes inconnues {sorted(unknown)} : paragraphe ignoré"); continue
        # --- texte
        work = URIRef(B + "work/" + it["work"]); para = URIRef(B + "paragraph/" + pid)
        g.add((work, RDF.type, FID.Work)); g.add((work, FID.title, S(it["work_title"]))); g.add((work, RDFS.label, Literal(it["work_title"], lang="fr")))
        g.add((para, RDF.type, FID.Paragraph)); g.add((para, FID.inWork, work)); g.add((work, FID.hasParagraph, para))
        g.add((para, FID.text, S(text))); g.add((para, FID.sha256, S(hashlib.sha256(text.encode("utf-8")).hexdigest())))
        m = re.search(r"_P(\d+)$", pid)
        if m: g.add((para, FID.number, I(m.group(1))))
        U = {}
        for u in units:
            iu = URIRef(f"{B}unit/{pid}/{u['unit']}"); U[u["unit"]] = iu
            g.add((iu, RDF.type, FID.Unit)); g.add((iu, FID.inParagraph, para)); g.add((para, FID.hasUnit, iu))
            g.add((iu, FID.rank, I(u["unit"]))); g.add((iu, FID.charStart, I(u["start"]))); g.add((iu, FID.charEnd, I(u["end"]))); g.add((iu, FID.text, S(u["text"])))
            if u["unit"] in labels:
                dt, ce = LABELS[labels[u["unit"]]]
                g.add((iu, FID.discourseType, dt))
                if ce: g.add((iu, FID.certainty, ce))
        # --- T1 dérivé
        fid = [n for n, l in labels.items() if l in ("DIL", "DIL_AMBIGUOUS")]
        if fid: g.add((para, FID.containsFID, Literal(True)))
        elif len(labels) == len(units) and labels: g.add((para, FID.containsFID, Literal(False)))
        # --- passages : suites de propositions consécutives, même type et même certitude, hors récit
        runs, cur = [], None
        for n in range(len(units)):
            l = labels.get(n)
            if l and l != "NARRATION":
                if cur and cur["label"] == l and cur["units"][-1] == n - 1: cur["units"].append(n)
                else: cur = {"label": l, "units": [n]}; runs.append(cur)
            else: cur = None
        j = a.get("justification") or {}
        # --- marques (localisées dans leur proposition, sans rien deviner)
        marks = {}; mark_pos = []
        for k, mk in enumerate(sorted(j.get("marks") or [], key=lambda x: (x.get("unit", -1), str(x.get("form"))))):
            t, f, n = mk.get("mark_type"), (mk.get("form") or "").strip(), mk.get("unit")
            if t not in MARK_TYPES: err(f"marque « {t}={f} » : type inconnu"); continue
            if n not in U: err(f"marque « {t}={f} » : proposition {n} inexistante"); continue
            u = units[n]
            if mk.get("start") is not None:   # décalage fourni par l'annotation : on le vérifie, on ne le devine pas
                s0 = int(mk["start"]); e0 = s0 + len(f)
                if not (u["start"] <= s0 and e0 <= u["end"] and norm(text[s0:e0]) == norm(f)):
                    err(f"marque « {t}={f} » : le décalage {s0} ne correspond pas au texte de la proposition {n}"); continue
            else:
                loc = locate(u["text"], f)
                if not loc: err(f"marque « {t}={f} » introuvable dans la proposition {n}"); continue
                s0, e0 = u["start"] + loc[0], u["start"] + loc[1]
            im = URIRef(f"{B}mark/{pid}/{n}_{s0}_{t}")
            if im in marks and (im, FID.charEnd, I(e0)) not in g: im = URIRef(f"{B}mark/{pid}/{n}_{s0}_{t}_{e0}")   # deux empans de même type commencent au même endroit : le second prend sa fin dans l'URI
            marks[im] = n; mark_pos.append((im, s0, e0))
            g.add((im, RDF.type, FID.Mark)); g.add((im, FID.markType, FID[t])); g.add((im, FID.form, S(text[s0:e0])))
            g.add((im, FID.inUnit, U[n])); g.add((im, FID.charStart, I(s0))); g.add((im, FID.charEnd, I(e0)))
        shown = set()
        for t in j.get("mark_types_shown") or []:
            if t in MARK_TYPES: shown.add(t)
            else: err(f"type de marque affirmé « {t} » : type inconnu")
        intro = j.get("introducer_unit")
        if intro is not None and intro not in U: err(f"proposition introductrice {intro} inexistante"); intro = None
        first_fid = True
        for k, r in enumerate(runs, 1):
            ps = URIRef(f"{B}passage/{pid}/{k}"); dt, ce = LABELS[r["label"]]
            g.add((ps, RDF.type, FID.Passage)); g.add((ps, FID.passageIn, para)); g.add((para, FID.hasPassage, ps)); g.add((ps, FID.rank, I(k))); g.add((ps, FID.discourseType, dt))
            if ce: g.add((ps, FID.certainty, ce))
            for n in r["units"]: g.add((ps, FID.coversUnit, U[n]))
            g.add((ps, FID.charStart, I(units[r["units"][0]]["start"]))); g.add((ps, FID.charEnd, I(units[r["units"][-1]]["end"])))
            is_fid = dt == FID.FreeIndirectDiscourse
            if is_fid and a.get("dil_speaker") and a["dil_speaker"].strip() not in ("?", ""):
                nm = a["dil_speaker"].strip(); c = URIRef(B + "character/" + slug(nm))
                g.add((c, RDF.type, FID.Character)); g.add((c, RDFS.label, Literal(nm, lang="fr"))); g.add((ps, FID.speaker, c))
            ok_intro = intro is not None and intro < r["units"][0] and (is_fid and first_fid)
            if ok_intro: g.add((ps, FID.introducedBy, U[intro]))
            if is_fid: first_fid = False
            for im, n in marks.items():
                if n in r["units"] or (ok_intro and n == intro): g.add((ps, FID.hasMark, im))
            if is_fid:
                for t in shown: g.add((ps, FID.showsMarkType, FID[t]))
        if intro is not None and not any((None, FID.introducedBy, U[intro]) in g for _ in [0]):
            err(f"proposition introductrice {intro} sans passage de DIL qui la suive : non retenue")
        # --- raisonnement : une étape par ligne
        steps = [s.strip() for s in re.split(r"\n+", j.get("reasoning") or "") if s.strip()]
        if steps:
            rs = URIRef(f"{B}reasoning/{pid}"); g.add((rs, RDF.type, FID.Reasoning)); g.add((rs, FID.explains, para))
            for k, s in enumerate(steps, 1):
                st = URIRef(f"{B}reasoning/{pid}/step{k}"); g.add((st, RDF.type, FID.Step)); g.add((rs, FID.hasStep, st))
                g.add((st, FID.rank, I(k))); g.add((st, FID.stepText, S(s)))
                # --- liens de l'étape vers le texte, les propositions, les marques et les types de marques (voir outils/ancrer_etapes.py)
                an = ancrer(s, text, units, mark_pos)
                if an["span"]: g.add((st, FID.charStart, I(an["span"][0]))); g.add((st, FID.charEnd, I(an["span"][1])))
                for n in an["units"]: g.add((st, FID.aboutUnit, U[n]))
                for im in an["marks"]: g.add((st, FID.citesMark, im))
                for t in sorted(an["types"]): g.add((st, FID.evokesMarkType, FID[t]))
                if ancrage is not None: ancrage.append({"paragraph_id": pid, "step": k, "statut": an["statut"], "empan": "" if not an["span"] else f"{an['span'][0]}-{an['span'][1]}", "unites": " ".join(map(str, an["units"])), "marques": len(an["marks"]), "types_evoques": " ".join(sorted(an["types"]))})
    return g

def lier_wikidata(g, liens_dir):
    """owl:sameAs vers Wikidata, uniquement pour les œuvres et personnages listés avec un QID dans liens/*.csv."""
    from rdflib.namespace import OWL
    WD = "http://www.wikidata.org/entity/"; ok = re.compile(r"^Q[1-9][0-9]*$"); n = 0
    for fn, cle, nom, typ, pre, filtre in (("oeuvres.csv", "oeuvre", "oeuvre", FID.Work, "work/", None), ("personnages.csv", "nom_retenu", "nom_retenu", FID.Character, "character/", "lie")):
        path = os.path.join(liens_dir, fn)
        if not os.path.exists(path): continue
        for r in csv.DictReader(open(path, encoding="utf-8")):
            if filtre and r.get("statut") != filtre: continue
            if not ok.match(r["wikidata"]): continue
            u = URIRef(B + pre + (r["oeuvre"] if fn == "oeuvres.csv" else slug(r["nom_retenu"])))
            if (u, RDF.type, typ) in g: g.add((u, OWL.sameAs, URIRef(WD + r["wikidata"]))); n += 1
    return n

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("annotations"); ap.add_argument("--regles", default=None, help="fichier Turtle des règles fixes (défaut : regles/regles_guide.ttl)"); ap.add_argument("-o", "--out", default=os.path.join(HERE, "kg"))
    ap.add_argument("--liens", default=os.path.join(HERE, "liens"), help="dossier des tables de liens Wikidata (oeuvres.csv, personnages.csv) ; « none » = aucun lien")
    args = ap.parse_args()
    d = json.load(open(args.annotations, encoding="utf-8"))
    items = d["items"] if isinstance(d, dict) else d
    errors = []; ancrage = []; g = populate(items, errors, ancrage)
    nl = 0 if args.liens == "none" else lier_wikidata(g, args.liens)
    os.makedirs(args.out, exist_ok=True)
    g.serialize(os.path.join(args.out, "donnees.ttl"), format="turtle")
    full = Graph(); full.parse(os.path.join(HERE, "ontologie", "fid_ontology.ttl")); [full.add(t) for t in g]
    rf = args.regles or os.path.join(HERE, "regles", "regles_guide.ttl")
    if os.path.exists(rf) and rf != "none": [full.add(t) for t in Graph().parse(rf, format="turtle")]   # règles fixes : un fichier à part, fusionné dans le KG
    rm = os.path.join(HERE, "regles", "regles_fouillees.ttl")
    if os.path.exists(rm) and args.regles != "none": [full.add(t) for t in Graph().parse(rm, format="turtle")]   # règles fouillées par AMIE (outils/fouiller_regles.py), fichier à part
    rb = os.path.join(HERE, "regles", "banque", "banque_regles.ttl")   # banque de règles (outils/fouiller_banque.py), fichier à part
    if os.path.exists(rb) and args.regles != "none": [full.add(t) for t in Graph().parse(rb, format="turtle")]
    full = to_canonical_graph(full)
    lines = sorted(full.serialize(format="nt").splitlines()); open(os.path.join(args.out, "fid_kg.nt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    with open(os.path.join(args.out, "erreurs.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["paragraph_id", "probleme"], lineterminator="\n"); w.writeheader(); w.writerows(errors)
    with open(os.path.join(args.out, "ancrage_etapes.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["paragraph_id", "step", "statut", "empan", "unites", "marques", "types_evoques"], lineterminator="\n"); w.writeheader(); w.writerows(ancrage)
    na = sum(1 for a in ancrage if a["statut"].startswith("ancrée")); nt = sum(1 for a in ancrage if a["types_evoques"])
    print(f"étapes : {len(ancrage)} ; ancrées dans le texte : {na} ; avec au moins un type de marque évoqué : {nt} → ancrage_etapes.csv")
    print(f"{len(g)} triplets de données dont {nl} lien(s) owl:sameAs vers Wikidata ; {len(errors)} problème(s) signalé(s) → erreurs.csv")
if __name__ == "__main__": main()
