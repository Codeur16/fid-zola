#!/usr/bin/env python3
"""Contrôles des datasets de fine-tuning : fidélité au KG, règles recomptées sans AMIE, absence de fuite, séparation expert / silver, déterminisme.
Code de sortie 1 si un contrôle échoue."""
import os, re, sys, json, csv, hashlib, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "outils"))
import construire_dataset as D
res = []
def check(name, ok, detail=""): res.append(bool(ok)); print(("  OK    " if ok else "  ÉCHEC ") + name + (f"  {str(detail)[:200]}" if detail else ""))
def lire(path): return [json.loads(l) for l in open(path, encoding="utf-8")]
V = ("nocot", "cot_kg", "cot"); S = ("train", "dev", "test")
recs, sp, mined, eff = D.construire(); par = {r["id"]: r for r in recs}
data = {v: {s: lire(os.path.join(ROOT, "dataset", v, f"{s}.jsonl")) for s in S} for v in V}
n = sum(len(x) for x in data["cot"].values())
check("358 exemples experts, chacun dans un découpage et un seul", n == len(recs) == 358 == len({r["id"] for s in data["cot"].values() for r in s}), n)
check("les trois variantes ont les mêmes identifiants dans le même découpage, les mêmes questions", all([r["id"] for r in data[v][s]] == [r["id"] for r in data["nocot"][s]] and all(a["messages"][1] == b["messages"][1] for a, b in zip(data[v][s], data["nocot"][s])) for v in V for s in S))
def split_cot(ans): cot, js = ans.rsplit("\n\nAnswer: ", 1); return cot, js
bad = collections.defaultdict(list)
for s in S:
    for a, b, c in zip(data["nocot"][s], data["cot_kg"][s], data["cot"][s]):
        c_list = [c]
        rec = par[a["id"]]; t = D.cible(rec)
        if json.loads(a["messages"][2]["content"]) != t: bad["json_nocot"].append(a["id"])
        for x in (b, c):
            cot, js = split_cot(x["messages"][2]["content"])
            if json.loads(js) != t: bad["json_cot"].append(x["id"])
            if not set(t["fid_units"]) <= set(range(len(rec["texts"]))): bad["unites"].append(x["id"])
            hors_expert = cot.split("\n\n")[0] + "\n" + "\n".join(l for l in cot.splitlines() if l.startswith("Conclusion")) if x in c_list else re.sub(r"Raisonnement :\n.*?\n\nRègles :", "Règles :", cot, flags=re.S)
            txt = x["messages"][1]["content"]
            for f in re.findall(r"«([^»]+)»", hors_expert.replace("pronom « on »", "pronom")):
                if f not in txt: bad["forme"].append((x["id"], f))
            for k in re.findall(r"\bunités? (\d+)", cot):
                if int(k) >= len(rec["texts"]): bad["unite_citee"].append((x["id"], k))
            last = [l for l in cot.splitlines() if l.startswith("Conclusion")][0]
            if t["contains_fid"]:
                k0, k1 = min(t["fid_units"]), max(t["fid_units"])
                if f"unité {k0} " not in last and f"unités {k0}–" not in last: bad["conclusion"].append(x["id"])
                if ("ambigu" in last) != (t["certainty"] == "ambiguous") and t["certainty"] == "ambiguous": bad["conclusion"].append(x["id"])
            elif "aucune unité" not in last: bad["conclusion"].append(x["id"])
check("la réponse JSON de chaque exemple = ce que dit le KG (nocot, cot_kg, cot)", not bad["json_nocot"] and not bad["json_cot"], (bad["json_nocot"] + bad["json_cot"])[:3])
check("numéros de propositions valides, dans la réponse et dans les textes", not bad["unites"] and not bad["unite_citee"], (bad["unites"] + bad["unite_citee"])[:3])
check("chaque forme citée entre « » hors section Raisonnement est dans le paragraphe", not bad["forme"], bad["forme"][:3])
check("la conclusion du raisonnement est cohérente avec la réponse", not bad["conclusion"], bad["conclusion"][:3])
# règles citées : guides recalculées par SPARQL, fouillées recomptées sans AMIE
g, _ = D.charger(D.EXPERT); fired, info = D.regles_guide(g)
mt = {r["id"]: r for r in mined}; badr = []; faux = []
for s in S:
    for x in data["cot_kg"][s] + data["cot"][s]:
        rec = par[x["id"]]; cot, _ = split_cot(x["messages"][2]["content"]); ok_g = {rid for p in rec["P"] for rid in fired.get(p["iri"], [])}; tl = [D.types_localises(p) for p in rec["P"]]
        for rid in set(re.findall(r"\b(G\d\d)\b", cot)):
            if rid not in ok_g: badr.append((x["id"], rid))
        for rid in set(re.findall(r"\b((?:MT\d\d)|(?:BT\d{4}))\b", cot)):
            if rid not in mt or not any(set(mt[rid]["types"]) <= t and not (set(mt[rid]["exclut"]) & t) for t in tl): badr.append((x["id"], rid))
check("chaque règle citée se déclenche sur le paragraphe (guide : requête SPARQL du KG ; fouillées : types exigés présents)", not badr, badr[:3])
train_p = [(D.etiquette(p), frozenset(D.types_localises(p))) for r in recs if sp[r["id"]] == "train" for p in r["P"]]
for r in mined:
    body = [l for l, T in train_p if set(r["types"]) <= T and not (set(r["exclut"]) & T)]
    if len(body) != r["body_size"] or sum(l == r["conclut"] for l in body) != r["support"]: faux.append((r["id"], r["support"], r["body_size"], sum(l == r["conclut"] for l in body), len(body)))
check("support et corps de chaque règle fouillée recomptés à la main sur les seuls passages train (sans AMIE)", not faux and len(mined) > 0, faux[:3])
# fuite
grp = collections.defaultdict(set)
for s in S:
    for r in data["cot"][s]: grp[par[r["id"]]["grp"]].add(s)
check("un même (œuvre, page) n'est jamais dans deux découpages", all(len(v) == 1 for v in grp.values()))
def shingles(t, k=8): w = re.findall(r"\w+", t.lower()); return {" ".join(w[i:i + k]) for i in range(len(w) - k + 1)}
sh = {s: set().union(*[shingles(r["messages"][1]["content"]) for r in data["nocot"][s]]) for s in S}
check("aucun passage de 8 mots commun entre découpages", all(len(sh[a] & sh[b]) == 0 for a in S for b in S if a < b), {(a, b): len(sh[a] & sh[b]) for a in S for b in S if a < b})
check("dev et test ne contiennent que des exemples experts", all(r["source"] == "expert" for v in V for s in ("dev", "test") for r in data[v][s]))
check("chaque découpage contient des positifs et des négatifs, et chaque œuvre figure dans le test", all({json.loads(r["messages"][2]["content"])["contains_fid"] for r in data["nocot"][s]} == {True, False} for s in S) and {par[r["id"]]["work"] for r in data["nocot"]["test"]} == {r["work"] for r in recs})
ref = lire(os.path.join(ROOT, "dataset", "reference_expert.jsonl"))
long_ = [l for x in ref for l in x["raisonnement_expert"] if len(l) > 60]
txt = {v: " ".join(r["messages"][2]["content"] for s in S for r in data[v][s]) for v in V}
check("le raisonnement de l'expert est absent de nocot et cot_kg, présent dans cot", not any(l in txt["nocot"] or l in txt["cot_kg"] for l in long_) and sum(l in txt["cot"] for l in long_) > 0.8 * len(long_), sum(l in txt["cot"] for l in long_))
check("nocot : la réponse est le JSON seul", all(re.fullmatch(r"\{.*\}", r["messages"][2]["content"]) for s in S for r in data["nocot"][s]))

# format du CoT « à la main » : sections, ordre, reprise fidèle du texte des experts
SECT = ["Faits :", "Raisonnement (les indices, un à un) :", "Règles appliquées :", "Effets :", "Conclusion", "Raisonnement final :"]
ex = json.load(open(os.path.join(ROOT, "donnees_fusion_358", "annotations_expertes_extras.json"), encoding="utf-8"))
mauvais_ordre, manque_final, rules_alt, eff_alt = [], [], [], []
for s in S:
    for x in data["cot"][s]:
        cot, _ = split_cot(x["messages"][2]["content"]); pos = [cot.find("\n" + k) if k != "Faits :" else cot.find(k) for k in SECT]
        pres = [q for q in pos if q >= 0]
        if pres != sorted(pres) or pos[0] != 0 or pos[4] < 0 or pos[5] < 0: mauvais_ordre.append(x["id"])
        fin = cot.split("Raisonnement final :\n")[-1]
        if len(fin) < 60 or "\n" in fin.strip(): manque_final.append(x["id"])
        e = ex[x["id"]]
        for r_ in (e.get("regles_expert") or []):
            if not re.search(re.escape(re.sub(r"^\s*R(?:èg)?\w*\s*(\d+)\s*[:.]?\s*", "", r_.strip())[:60]), cot): rules_alt.append((x["id"], r_[:40]))
        for l_ in (e.get("raisonnement_expert") or []):
            t_ = re.sub(r"\s*R\d(?:\s*(?:et|,)\s*R\d)*\s+s[’']appliquent?\.", "", l_).strip()
            if t_[1:50] not in cot: eff_alt.append((x["id"], t_[:40]))
check("cot : sections dans l'ordre Faits, Raisonnement, Règles appliquées, Effets, Conclusion, Raisonnement final (dernière)", not mauvais_ordre, mauvais_ordre[:3])
check("cot : le Raisonnement final est un seul paragraphe de langage naturel", not manque_final, manque_final[:3])
check("cot : règles « Si… alors… » et étapes de raisonnement des experts reprises sans modification", not rules_alt and not eff_alt, (rules_alt + eff_alt)[:3])
def h():
    r2, s2, m2, _ = D.construire(); return hashlib.sha256(json.dumps([[r["id"], D.cible(r), D.cot_expert_texte(r, m2)[0], s2[r["id"]]] for r in r2], ensure_ascii=False).encode()).hexdigest()
check("construction déterministe (deux exécutions, AMIE comprise)", h() == h())
print(f"\n{sum(res)}/{len(res)} contrôles réussis"); sys.exit(0 if all(res) else 1)
