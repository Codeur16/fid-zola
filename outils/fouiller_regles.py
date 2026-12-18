#!/usr/bin/env python3
"""Fouille de règles avec AMIE 3 sur les passages d'un KG FID-Zola.

Faits donnés à AMIE (un passage = une entité) :
    passage  discours  <DIL|AUTRE>                         (DIL « ambigu » compris ; AUTRE = discours direct ou indirect)
    passage  a_type_de_marque  <type>                      (types des marques localisées du passage + types affirmés pour tout le passage)
Cible : discours(p, DIL). Biais AMIE « oneVar » (une seule variable, constante en tête). Règle lue : « a_type_de_marque(p, X) ∧ … ⇒ discours(p, DIL) ». AMIE ne fouille pas de négation : ses règles disent « ces types présents ⇒ DIL », jamais « tel type absent ».
Mesures lues dans la sortie d'AMIE : support, couverture de tête (head coverage), confiance standard. On ajoute le GAIN (lift) =
confiance / fréquence du DIL parmi tous les passages : une règle n'est gardée que si son gain est > 1 (elle fait mieux que « tout est DIL »).
Limite : seuls les passages existent dans le graphe (pas les paragraphes de récit) ; les passages hors DIL sont du discours direct ou indirect.
Par défaut seuls les types de marques LOCALISÉS dans le passage comptent (hasMark/markType). Les types simplement affirmés pour tout le passage
(showsMarkType) ne sont écrits que pour le DIL : les utiliser avantagerait mécaniquement le DIL ; option --avec-affirmes pour les inclure (à ne pas publier comme résultat).
Sélection des règles : support ≥ MINS, confiance ≥ MINC, gain > 1 ; une règle plus spécifique n'est gardée que si elle est strictement plus sûre que chacune de ses sous-règles.
Évaluation : (1) règles fouillées et règles du guide sur le KG de fouille (appartenance : les règles fouillées y ont été apprises, donc chiffres optimistes) ;
(2) sur un KG externe (--externe) : contrôle de transfert, non vérité de référence.
Usage : python3 outils/fouiller_regles.py KG.nt SORTIE_DIR [--externe KG2.nt] [--mins 3] [--minc 0.9]"""
import os, sys, re, csv, subprocess, argparse, collections
from rdflib import Graph, Namespace, RDF
HERE = os.path.dirname(os.path.abspath(__file__)); JAR = os.path.join(HERE, "amie", "amie-dev.jar")
F = Namespace("https://w3id.org/fid-zola/ontology#")
def loc(u): return str(u).rsplit("#", 1)[-1]

LAB = {"FreeIndirectDiscourse": "DIL", "DirectDiscourse": "DIRECT", "IndirectDiscourse": "INDIRECT"}
CONC = {"DIL": "FreeIndirectDiscourse", "DIRECT": "DirectDiscourse", "INDIRECT": "IndirectDiscourse"}
def faits(kgf, affirmes=False):
    g = Graph(); g.parse(kgf, format="nt"); rows = []; n_fid = 0; passages = {}
    for p in sorted(g.subjects(RDF.type, F.Passage), key=str):
        d = loc(g.value(p, F.discourseType)); fid = d == "FreeIndirectDiscourse"; lab = LAB.get(d, d)
        pid = re.sub(r"[^A-Za-z0-9_]", "_", str(p).rsplit("/data/", 1)[-1])
        types = {loc(g.value(m, F.markType)) for m in g.objects(p, F.hasMark)}
        if affirmes: types |= {loc(t) for t in g.objects(p, F.showsMarkType)}
        rows.append((pid, "discours", lab)); n_fid += fid
        rows += [(pid, "a_type_de_marque", t) for t in sorted(types)]
        passages[pid] = (lab, frozenset(types))
    return rows, n_fid, len(passages), passages

def lire(sortie, eff, n_pass):
    res = []
    for line in open(sortie, encoding="utf-8"):
        if "=>" not in line: continue
        cols = line.rstrip("\n").split("\t")
        if len(cols) < 6: continue
        body, head = [x.strip() for x in cols[0].split("=>")]
        m = re.fullmatch(r"\?a\s+discours\s+(DIL|DIRECT|INDIRECT)", head)
        if not m: continue
        atoms = re.findall(r"(\?\w+)\s+(\w+)\s+(\S+)", body)
        if not atoms or any(sj != "?a" or r_ != "a_type_de_marque" for sj, r_, o in atoms): continue
        sup, corps, lab = int(float(cols[4])), int(float(cols[5])), m.group(1)
        # AMIE (biais oneVar) rapporte la couverture de tête par rapport à tous les passages ; on la recalcule : support / passages de la classe conclue
        res.append({"conclut": lab, "types": sorted({o for sj, r_, o in atoms}), "support": sup, "body_size": corps, "confidence": sup / corps,
                    "head_coverage": sup / eff[lab], "lift": (sup / corps) / (eff[lab] / n_pass)})
    return res

def selectionner(rules, mins, minc):
    ok = [r for r in rules if r["support"] >= mins and r["confidence"] >= minc and r["lift"] > 1]
    out = []
    for r in ok:
        subs = [q for q in rules if q["conclut"] == r["conclut"] and set(q["types"]) < set(r["types"]) and q["support"] >= mins]
        if all(r["confidence"] > q["confidence"] for q in subs): out.append(r)
    out.sort(key=lambda r: ({"DIL": 0, "DIRECT": 1, "INDIRECT": 2}[r["conclut"]], -r["support"], -r["confidence"], r["types"]))
    for k, r in enumerate(out, 1): r["id"] = f"M{k:02d}"
    return out

def evaluer(regle, passages):
    req, ex, lab = set(regle["requiert"]), set(regle.get("exclut", ())), regle.get("conclut", "DIL")
    tires = [(l, T) for l, T in passages.values() if req <= T and not (ex & T)]
    tp = sum(l == lab for l, _ in tires); nc = sum(l == lab for l, _ in passages.values())
    return {"declenche": len(tires), "corrects": tp, "precision": round(tp / len(tires), 3) if tires else None, "rappel": round(tp / nc, 3) if nc else None}

def fouiller(P, out, mins=3, minc=0.7, maxad=4):
    """P : {id_passage: (étiquette DIL|DIRECT|INDIRECT, types)} ; écrit faits_amie.tsv et sortie_amie.txt dans out ; retourne (règles retenues, règles lues, effectifs)."""
    os.makedirs(out, exist_ok=True); rows = []
    for pid in sorted(P):
        rows.append((pid, "discours", P[pid][0])); rows += [(pid, "a_type_de_marque", t) for t in sorted(P[pid][1])]
    tsv = os.path.join(out, "faits_amie.tsv"); open(tsv, "w", encoding="utf-8").write("\n".join("\t".join(r) for r in rows) + "\n")
    sortie = os.path.join(out, "sortie_amie.txt")
    cmd = ["java", "-jar", JAR, "-mins", str(mins), "-minc", "0.5", "-maxad", str(maxad), "-bias", "oneVar", "-const", "-htr", "discours", tsv]
    out_txt = ""
    for essai in range(3):   # la JVM d'AMIE ne s'arrête parfois pas après la fin de la fouille : on coupe après 90 s et on garde la sortie si elle est complète
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        try: out_txt, _ = proc.communicate(timeout=90)
        except subprocess.TimeoutExpired:
            proc.kill(); out_txt, _ = proc.communicate()
        if re.search(r"^\d+ rules mined\.", out_txt, re.M): break
    else: raise RuntimeError("AMIE n'a pas terminé la fouille")
    open(sortie, "w", encoding="utf-8").write(out_txt)
    eff = collections.Counter(l for l, _ in P.values()); toutes = lire(sortie, eff, len(P))
    return selectionner(toutes, mins, minc), toutes, eff

def regles_guide(path):
    g = Graph(); g.parse(path, format="turtle")
    out = []
    for r in sorted(g.subjects(RDF.type, F.GuideRule), key=str):
        out.append({"id": str(r).rsplit("/", 1)[-1], "requiert": sorted(loc(t) for t in g.objects(r, F.requiresMarkType)), "exclut": sorted(loc(t) for t in g.objects(r, F.excludesMarkType)),
                    "certitude": loc(g.value(r, F.concludesCertainty)) if g.value(r, F.concludesCertainty) else "Certain"})
    return out

def ttl(rules, n_pass):
    L = ["@prefix fid: <https://w3id.org/fid-zola/ontology#> .", "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .", "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .", ""]
    for r in rules:
        nom = " + ".join(r["types"]); cn = {"DIL": "du discours indirect libre", "DIRECT": "d'un discours direct", "INDIRECT": "d'un discours indirect"}[r["conclut"]]
        txt = f"Règle fouillée (AMIE 3) : si un passage contient des marques localisées de type {', '.join(r['types'])}, alors il s'agit {cn} ({r['support']} passages corrects sur {r['body_size']} où le corps est vrai, parmi {n_pass} passages)."
        L += [f"<https://w3id.org/fid-zola/data/rule/{r['id']}> a fid:MinedRule ;", f'    rdfs:label "{r["id"]} — {nom}"@en ;', f"    fid:concludes fid:{CONC[r['conclut']]} ;",
              "    fid:requiresMarkType " + ",\n        ".join("fid:" + t for t in r["types"]) + " ;",
              f'    fid:support "{r["support"]}"^^xsd:nonNegativeInteger ;', f'    fid:headCoverage "{r["head_coverage"]:.3f}"^^xsd:decimal ;', f'    fid:confidence "{r["confidence"]:.3f}"^^xsd:decimal ;',
              f'    fid:ruleText "{txt}"^^xsd:string .', ""]
    return "\n".join(L)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("kg"); ap.add_argument("out"); ap.add_argument("--externe", default=None)
    ap.add_argument("--mins", type=int, default=3); ap.add_argument("--minc", type=float, default=0.9); ap.add_argument("--maxad", type=int, default=4); ap.add_argument("--avec-affirmes", action="store_true")
    ap.add_argument("--regles-guide", default=os.path.join(HERE, "..", "regles", "regles_guide.ttl")); ap.add_argument("--ttl", default=None)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    rows, n_fid, n_pass, P = faits(a.kg, a.avec_affirmes)
    sel, toutes, eff = fouiller(P, a.out, a.mins, a.minc, a.maxad)
    print(f"{n_pass} passages {dict(eff)} ; AMIE : {len(toutes)} règle(s) lue(s) ; retenues : {len(sel)}")
    ext = None; _, _, _, Paff = faits(a.kg, True); Eaff = None
    if a.externe: _, nf2, np2, ext = faits(a.externe, a.avec_affirmes); Eaff = faits(a.externe, True)[3]; print(f"externe : {np2} passages ({nf2} de DIL, base {nf2 / np2:.3f})")
    lignes = []
    def ligne(origine, r, regle):
        d = {"id": r["id"], "origine": origine, "conclut": regle.get("conclut", "DIL"), "requiert": "+".join(regle["requiert"]), "exclut": "+".join(regle.get("exclut", ())), "certitude": regle.get("certitude", "Certain")}
        e = evaluer(regle, P); d.update({f"fouille_{k}": v for k, v in e.items()})
        d.update({f"fouille_aff_{k}": v for k, v in evaluer(regle, Paff).items()})   # + types affirmés pour tout le passage (écrits seulement pour le DIL : biaisé en faveur des règles du DIL)
        if ext is not None: d.update({f"externe_{k}": v for k, v in evaluer(regle, ext).items()}); d.update({f"externe_aff_{k}": v for k, v in evaluer(regle, Eaff).items()})
        if "support" in r: d.update({"support_amie": r["support"], "couverture_tete": round(r["head_coverage"], 3), "confiance_amie": round(r["confidence"], 3), "gain": round(r["lift"], 2)})
        lignes.append(d)
    for r in sel: ligne("fouillee_AMIE", r, {"requiert": r["types"], "conclut": r["conclut"]})
    for r in regles_guide(a.regles_guide): ligne("guide", r, r)
    champs = list(dict.fromkeys(k for d in lignes for k in d))
    with open(os.path.join(a.out, "evaluation_regles.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, champs, lineterminator="\n", restval=""); w.writeheader(); w.writerows(lignes)
    if a.ttl: open(a.ttl, "w", encoding="utf-8").write(ttl(sel, n_pass))
    for d in lignes: print(d["id"], d["origine"][:6], d["conclut"], d["requiert"], "-", d["exclut"] or "", "|", "fouille", d.get("fouille_declenche"), d.get("fouille_precision"), d.get("fouille_rappel"), "| +affirmés", d.get("fouille_aff_declenche"), d.get("fouille_aff_precision"), d.get("fouille_aff_rappel"), "| externe", d.get("externe_declenche"), d.get("externe_precision"), d.get("externe_rappel"))
