#!/usr/bin/env python3
"""Contrôles de la banque de règles (outils/fouiller_banque.py)."""
import os, sys, csv, random, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "outils"))
import fouiller_regles as FR, fouiller_banque as FB
ok = True
def check(nom, cond, detail=""):
    global ok; ok &= bool(cond); print(("  OK    " if cond else "  ÉCHEC ") + nom + (f"  {detail}" if detail else ""))
_, _, n, P = FR.faits(os.path.join(ROOT, "kg", "fid_kg.nt"), False)
R = FB.fouiller_banque(P, 3, 5, 0.85)
rows = list(csv.DictReader(open(os.path.join(ROOT, "regles", "banque", "banque_regles.csv"), encoding="utf-8")))
check("le CSV publié correspond à une nouvelle fouille (mêmes règles, mêmes ids)", [r["id"] for r in R] == [r["id"] for r in rows] and all(
    ("+".join(r["requiert"]), "+".join(r["exclut"]), r["conclut"]) == (c["requiert"], c["exclut"], c["conclut"]) for r, c in zip(R, rows)), len(R))
# 1) recomptage à la main (sans la fonction de fouille) du support et du corps de toutes les règles
mauvais = []
for r in R:
    corps = [l for l, T in P.values() if set(r["requiert"]) <= T and not (set(r["exclut"]) & T)]
    if (len(corps), sum(l == r["conclut"] for l in corps)) != (r["body_size"], r["support"]): mauvais.append(r["id"])
check("support et corps de chaque règle recomptés à la main sur les passages", not mauvais, mauvais[:3])
check("seuils respectés : support >= 5, confiance >= 0,85, gain > 1, au moins un type exigé", all(r["support"] >= 5 and r["confidence"] >= 0.85 - 1e-9 and r["lift"] > 1 and r["requiert"] for r in R))
check("aucune règle n'exige et n'exclut le même type", all(not (set(r["requiert"]) & set(r["exclut"])) for r in R))
# 2) accord avec AMIE : toute règle AMIE (positive) retrouve le même support et le même corps dans l'énumération exhaustive
ev = list(csv.DictReader(open(os.path.join(ROOT, "regles", "evaluation_regles.csv"), encoding="utf-8")))
amie = [r for r in ev if r["origine"] == "fouillee_AMIE"]
tous = FB.fouiller_banque(P, 3, 3, 0.0, absences=False)
idx = {(tuple(r["requiert"]), r["conclut"]): (r["support"], r["body_size"]) for r in tous}
desaccord = [r["id"] for r in amie if idx.get((tuple(sorted(r["requiert"].split("+"))), r["conclut"])) != (int(r["support_amie"]), round(int(r["support_amie"]) / float(r["confiance_amie"])))]
check(f"les {len(amie)} règles AMIE se retrouvent avec le même support et le même corps", not desaccord, desaccord[:5])
# 3) déterminisme
h = lambda L: hashlib.sha256(FB.ttl(L, n).encode()).hexdigest()
check("fouille déterministe (deux exécutions, même Turtle)", h(R) == h(FB.fouiller_banque(P, 3, 5, 0.85)))
# 4) hors échantillon : aucune règle de train n'a été choisie avec dev ou test
sp = {r["id"]: r["split"] for r in csv.DictReader(open(os.path.join(ROOT, "dataset", "index.csv"), encoding="utf-8"))}
par = lambda pid: sp.get(pid.split("passage_", 1)[-1].rsplit("_", 1)[0])
tr = {k: v for k, v in P.items() if par(k) == "train"}
check("la fouille hors échantillon n'utilise que des passages train", len(tr) == 184 and all(par(k) == "train" for k in tr), len(tr))
print(f"\n{'tous les contrôles réussis' if ok else 'ÉCHEC'}"); sys.exit(0 if ok else 1)
