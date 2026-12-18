#!/usr/bin/env python3
"""Rassemble annotations/examples/**/*.json en UN fichier au format attendu par populate.py.
Usage : python3 outils/exemples_vers_peuplement.py [annotations/] [sortie.json]
Le fichier produit est la seule entrée du peuplement ; les noms de locuteurs peuvent ensuite être unifiés
avec outils/appliquer_personnages.py (table liens/personnages.csv).
"""
import sys, os, glob, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
base = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "annotations")
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "donnees_expertes_fusion", "annotations_expertes.json")
seg = json.load(open(os.path.join(base, "segmenter.json"), encoding="utf-8")).get("segmenter")
items = []
for fn in sorted(glob.glob(os.path.join(base, "examples", "*", "*.json"))):
    r = json.load(open(fn, encoding="utf-8"))
    items.append({
        "paragraph_id": r["paragraph_id"], "work": r["work"], "work_title": r["work_title"], "paragraph_text": r["text"],
        "units": [{"unit": u["n"], "start": u["char_start"], "end": u["char_end"], "text": u["text"]} for u in r["units"]],
        "annotation": {
            "unit_labels": [{"unit": u["n"], "label": u["label"]} for u in r["units"]],
            "dil_speaker": r.get("speaker") or "",
            "justification": {"introducer_unit": r.get("introducer_unit"),
                "marks": [{"unit": m["unit"], "mark_type": m["type"], "form": m["form"], "start": m["char_start"]} for m in r["marks"]],
                "mark_types_shown": r["mark_types_shown"], "reasoning": "\n".join(r["reasoning"])}}})
json.dump({"segmenteur": seg, "items": items}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{len(items)} exemples -> {out}")
