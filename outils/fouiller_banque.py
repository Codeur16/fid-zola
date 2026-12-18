#!/usr/bin/env python3
"""Banque de règles : fouille exhaustive de conjonctions de types de marques, présents ou absents.

Pourquoi ce mineur en plus d'AMIE : AMIE 3 élague (skyline, règles parfaites, exigence d'amélioration de la confiance) et ne sait pas
exprimer une absence ; sur 267 passages et 17 types de marques localisées il s'arrête à ~30 règles. Ce script énumère TOUTES les
conjonctions d'au plus K littéraux (« type présent » ou « type absent ») qui ont assez de support, avec les mêmes définitions qu'AMIE :
  support = passages où le corps est vrai ET le type de discours est celui de la tête ; confiance = support / passages où le corps est vrai ;
  couverture de tête = support / passages de la classe ; gain (lift) = confiance / fréquence de la classe.
Monde clos : un type « absent » est un type non noté parmi les marques localisées du passage (comme dans les règles du guide).
Au moins un littéral positif est exigé (une règle d'absences seules n'a rien à dire du texte).
La banque est REDONDANTE par construction (une règle et ses variantes plus spécifiques de même confiance sont toutes gardées) ;
--non-redondant ne garde que les règles strictement plus sûres que chacune de leurs généralisations.

Sorties (dans --out) : banque_regles.csv, banque_regles.ttl (instances fid:MinedRule, ids B0001…), banque_heldout.json (évaluation hors échantillon).
Usage : python3 outils/fouiller_banque.py KG.nt OUT [--maxk 3] [--mins 5] [--minc 0.85] [--non-redondant] [--split dataset/index.csv]
"""
import os, sys, csv, json, argparse, collections, itertools
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import fouiller_regles as FR

ORDRE = {"DIL": 0, "DIRECT": 1, "INDIRECT": 2}

def litteraux(types_presents, vocab):
    return frozenset(types_presents) | frozenset("sans_" + t for t in vocab if t not in types_presents)

def fouiller_banque(P, maxk=3, mins=5, minc=0.85, absences=True, non_redondant=False):
    """P : {id: (étiquette, types localisés)} -> liste de règles {requiert, exclut, conclut, support, body_size, confidence, head_coverage, lift}"""
    items = list(P.values()); n = len(items); eff = collections.Counter(l for l, _ in items)
    vocab = sorted({t for _, T in items for t in T})
    F = [(l, litteraux(T, vocab) if absences else frozenset(T)) for l, T in items]
    lits = sorted({x for _, T in F for x in T})
    stats = {}                                   # (corps, classe) -> (support, taille du corps)
    level = [frozenset([x]) for x in lits]; k = 1
    while level and k <= maxk:
        keep = []
        for S in level:
            cov = [l for l, T in F if S <= T]
            if len(cov) < mins: continue          # le corps doit déjà être vrai sur assez de passages : l'élagage ne perd aucune règle de support >= mins
            keep.append(S); c = collections.Counter(cov)
            for lab, s in c.items(): stats[(S, lab)] = (s, len(cov))
        level = sorted({a | frozenset([x]) for a in keep for x in lits if x > max(a)}, key=lambda S: sorted(S)); k += 1
    out = []
    for (S, lab), (s, b) in stats.items():
        conf = s / b; lift = conf / (eff[lab] / n)
        if s < mins or conf < minc or lift <= 1 or not any(not x.startswith("sans_") for x in S): continue
        if non_redondant:
            best = 0.0
            for x in S:
                sub = S - {x}
                if sub and (sub, lab) in stats: best = max(best, stats[(sub, lab)][0] / stats[(sub, lab)][1])
            if conf <= best: continue
        out.append({"requiert": sorted(x for x in S if not x.startswith("sans_")), "exclut": sorted(x[5:] for x in S if x.startswith("sans_")), "conclut": lab,
                    "support": s, "body_size": b, "confidence": conf, "head_coverage": s / eff[lab], "lift": lift})
    out.sort(key=lambda r: (ORDRE[r["conclut"]], -r["confidence"], -r["support"], len(r["requiert"]) + len(r["exclut"]), r["requiert"], r["exclut"]))
    for i, r in enumerate(out, 1): r["id"] = f"B{i:04d}"
    return out

def declenche(r, T): return set(r["requiert"]) <= T and not (set(r["exclut"]) & T)

def texte(r, n_pass):
    cn = {"DIL": "du discours indirect libre", "DIRECT": "d'un discours direct", "INDIRECT": "d'un discours indirect"}[r["conclut"]]
    ex = f", et aucune marque localisée de type {', '.join(r['exclut'])}" if r["exclut"] else ""
    return (f"Règle fouillée (banque exhaustive) : si un passage contient des marques localisées de type {', '.join(r['requiert'])}{ex}, alors il s'agit {cn} "
            f"({r['support']} passages corrects sur {r['body_size']} où le corps est vrai, parmi {n_pass} passages).")

def ttl(rules, n_pass, prefix="B"):
    L = ["@prefix fid: <https://w3id.org/fid-zola/ontology#> .", "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .", "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .", ""]
    for r in rules:
        nom = " + ".join(r["requiert"]) + ("".join(" − " + e for e in r["exclut"]))
        L += [f"<https://w3id.org/fid-zola/data/rule/{r['id']}> a fid:MinedRule ;", f'    rdfs:label "{r["id"]} — {nom}"@en ;', f"    fid:concludes fid:{FR.CONC[r['conclut']]} ;",
              "    fid:requiresMarkType " + ",\n        ".join("fid:" + t for t in r["requiert"]) + " ;"]
        if r["exclut"]: L.append("    fid:excludesMarkType " + ",\n        ".join("fid:" + t for t in r["exclut"]) + " ;")
        L += [f'    fid:support "{r["support"]}"^^xsd:nonNegativeInteger ;', f'    fid:headCoverage "{r["head_coverage"]:.3f}"^^xsd:decimal ;', f'    fid:confidence "{r["confidence"]:.3f}"^^xsd:decimal ;',
              f'    fid:ruleText "{texte(r, n_pass)}"^^xsd:string .', ""]
    return "\n".join(L)

def evaluer_ensemble(rules, passages):
    """précision par tir de règle, couverture, et exactitude du vote (règle la plus sûre, à égalité la plus soutenue) sur les passages couverts"""
    tirs = bons = couverts = vote_ok = 0; base = collections.Counter(l for l, _ in passages.values())
    for lab, T in passages.values():
        fired = [r for r in rules if declenche(r, T)]
        if not fired: continue
        couverts += 1; tirs += len(fired); bons += sum(r["conclut"] == lab for r in fired)
        best = max(fired, key=lambda r: (r["confidence"], r["support"])); vote_ok += best["conclut"] == lab
    n = len(passages); maj = max(base.values()) / n if n else 0
    return {"passages": n, "couverts": couverts, "couverture": round(couverts / n, 3) if n else None, "tirs": tirs,
            "precision_par_tir": round(bons / tirs, 3) if tirs else None, "exactitude_du_vote_sur_couverts": round(vote_ok / couverts, 3) if couverts else None,
            "classe_majoritaire": round(maj, 3)}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("kg"); ap.add_argument("out")
    ap.add_argument("--maxk", type=int, default=3); ap.add_argument("--mins", type=int, default=5); ap.add_argument("--minc", type=float, default=0.85)
    ap.add_argument("--non-redondant", action="store_true"); ap.add_argument("--split", default=None, help="dataset/index.csv : évalue hors échantillon (fouille sur train, test sur test)")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    _, _, n, P = FR.faits(a.kg, False)
    R = fouiller_banque(P, a.maxk, a.mins, a.minc, True, a.non_redondant)
    with open(os.path.join(a.out, "banque_regles.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["id", "conclut", "requiert", "exclut", "support", "corps", "confiance", "couverture_tete", "gain", "tirs_corrects", "tirs"])
        for r in R:
            ev = FR_eval = None
            tires = [(l, T) for l, T in P.values() if declenche(r, T)]
            w.writerow([r["id"], r["conclut"], "+".join(r["requiert"]), "+".join(r["exclut"]), r["support"], r["body_size"], round(r["confidence"], 3), round(r["head_coverage"], 3), round(r["lift"], 2),
                        sum(l == r["conclut"] for l, _ in tires), len(tires)])
    open(os.path.join(a.out, "banque_regles.ttl"), "w", encoding="utf-8").write(ttl(R, n))
    res = {"parametres": {"maxk": a.maxk, "mins": a.mins, "minc": a.minc, "non_redondant": a.non_redondant}, "passages": n, "regles": len(R),
           "par_classe": dict(collections.Counter(r["conclut"] for r in R)), "taille_du_corps": dict(collections.Counter(len(r["requiert"]) + len(r["exclut"]) for r in R)),
           "dans_l_echantillon": evaluer_ensemble(R, P)}
    if a.split:
        sp = {r["id"]: r["split"] for r in csv.DictReader(open(a.split, encoding="utf-8"))}
        par = lambda pid: sp.get(pid.split("passage_", 1)[-1].rsplit("_", 1)[0])
        tr = {k: v for k, v in P.items() if par(k) == "train"}; te = {k: v for k, v in P.items() if par(k) == "test"}; dv = {k: v for k, v in P.items() if par(k) == "dev"}
        Rt = fouiller_banque(tr, a.maxk, a.mins, a.minc, True, a.non_redondant)
        res["hors_echantillon"] = {"regles_apprises_sur_train": len(Rt), "passages_train": len(tr), "passages_dev": len(dv), "passages_test": len(te),
                                   "train": evaluer_ensemble(Rt, tr), "dev": evaluer_ensemble(Rt, dv), "test": evaluer_ensemble(Rt, te)}
    json.dump(res, open(os.path.join(a.out, "banque_bilan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))

if __name__ == "__main__": main()
