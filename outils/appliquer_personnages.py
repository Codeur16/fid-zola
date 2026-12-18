#!/usr/bin/env python3
"""Normalise les noms de locuteurs avant le peuplement, d'après liens/personnages.csv.
  - nom_retenu vide  -> aucun personnage n'est créé pour ce locuteur (le passage reste sans fid:speaker) ;
  - sinon            -> le nom retenu remplace le nom écrit par l'expert (variantes de graphie).
Usage : python3 outils/appliquer_personnages.py annotations_expertes.json sortie.json [liens/personnages.csv]
"""
import sys, os, json, csv, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src, dst = sys.argv[1], sys.argv[2]
csvp = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, "liens", "personnages.csv")
WORK = {"Germinal": "Germinal", "LAssommoir": "L'Assommoir", "LaBeteHumaine": "La Bête humaine"}
M = {(r["oeuvre"], r["nom_expert"]): r["nom_retenu"].strip() for r in csv.DictReader(open(csvp, encoding="utf-8"))}
data = json.load(open(src, encoding="utf-8")); n = collections.Counter(); inconnus = set()
for it in data["items"]:
    a = it["annotation"]; nm = (a.get("dil_speaker") or "").strip()
    if not nm or nm == "?": continue
    k = (WORK.get(it["work"], it["work"]), nm)
    if k not in M: inconnus.add(k); continue          # non listé : laissé tel quel, signalé
    if not M[k]: a["dil_speaker"] = None; n["sans personnage"] += 1
    elif M[k] != nm: a["dil_speaker"] = M[k]; n["renommé"] += 1
    else: n["inchangé"] += 1
json.dump(data, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(dict(n)); print("locuteurs absents de la table :", sorted(inconnus) or "aucun")
