#!/usr/bin/env python3
"""Construit annotations/ (un fichier JSON par exemple) à partir des annotations expertes déjà converties.

Entrées  : donnees_fusion_358/annotations_expertes.json, ..._extras.json, conversion_expertes_log.csv
Sorties  : annotations/examples/<oeuvre>/<ID>.json, annotations/index.csv, annotations/vocabulary/mark_types.json,
           annotations/not_converted.csv
Ne publie jamais les noms de fichiers sources (donc pas de noms d'experts) : le champ « sources » des extras n'est pas copié.
Usage : python3 outils/construire_exemples.py
"""
import os, re, csv, json, hashlib, shutil, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "donnees_fusion_358"); OUT = os.path.join(ROOT, "annotations")
PREFIX = {"Germinal": "G", "LAssommoir": "A", "LaBeteHumaine": "B"}; DIR = {"Germinal": "germinal", "LAssommoir": "lassommoir", "LaBeteHumaine": "labetehumaine"}
data = json.load(open(os.path.join(SRC, "annotations_expertes.json"), encoding="utf-8"))
extras = json.load(open(os.path.join(SRC, "annotations_expertes_extras.json"), encoding="utf-8"))
log = list(csv.DictReader(open(os.path.join(SRC, "conversion_expertes_log.csv"), encoding="utf-8")))
notes = collections.defaultdict(list); excluded = []
for r in log:
    if r["niveau"] == "attention": notes[r["exemple"]].append(r["message"])
    if r["niveau"] == "exclu": excluded.append(r)
items = data["items"]
def legacy_key(it):
    e = extras[it["paragraph_id"]]["exemple"]; return (int(e) if e.isdigit() else 10**6, it["paragraph_id"])
items = sorted(items, key=legacy_key)
VERDICT = {"DIL": ("DIL", None), "DIL_AMBIGUOUS": ("DIL_AMBIGUOUS", None)}
count = collections.Counter(); index = []
def dedup(ms):  # une même marque saisie deux fois par l'expert : une seule est gardée (même URI dans le graphe)
    seen, out = set(), []
    for m in ms:
        k = (m["unit"], m["type"], m["char_start"], m["form"])
        if k not in seen: seen.add(k); out.append(m)
    return out
if os.path.isdir(OUT):
    for d in ("examples",):
        shutil.rmtree(os.path.join(OUT, d), ignore_errors=True)
for it in items:
    pid = it["paragraph_id"]; ex = extras[pid]; a = it["annotation"]; j = a["justification"]
    w = it["work"]; count[w] += 1; eid = f"{PREFIX[w]}-{count[w]:04d}"
    tr = ex["type_reponse"]
    if tr.startswith("PAS_DE_DIL"):
        verdict = "NO_FID"; nf = {"NARRATION": "NARRATION", "DIRECT": "DIRECT", "INDIRECT": "INDIRECT", "MIXTE": "MIXED"}[tr.split(":")[1]]
    else:
        verdict, nf = VERDICT[tr][0], None
    labels = {u["unit"]: u["label"] for u in a["unit_labels"]}
    units = [{"n": u["unit"], "char_start": u["start"], "char_end": u["end"], "text": u["text"], "label": labels.get(u["unit"])} for u in it["units"]]
    rules = []
    for k, t in enumerate(ex.get("regles_expert") or [], 1):
        m = re.match(r"^\s*(?:R|Règle)\s*(\d+)\s*[:.]\s*(.*)$", t, re.S)
        rules.append({"id": f"R{m.group(1)}" if m else f"R{k}", "text": (m.group(2) if m else t).strip()})
    num = ex["exemple"]; legacy = f"ex{num}" if num.isdigit() else None
    rec = {
        "id": eid, "legacy_number": num if num.isdigit() else None, "legacy_header": ex.get("en_tete"),
        "work": w, "work_title": it["work_title"], "page": ex.get("page"), "source_reference": ex.get("reference_source"),
        "paragraph_id": pid, "text": it["paragraph_text"],
        "verdict": verdict, "non_fid_type": nf,
        "delimitation": ({"start": ex["debut_expert"], "end": ex["fin_expert"]} if verdict != "NO_FID" else None),
        "units": units,
        "speaker": (a.get("dil_speaker") or "").strip() or None, "introducer_unit": j.get("introducer_unit"),
        "marks": dedup([{"unit": m["unit"], "type": m["mark_type"], "form": m["form"], "char_start": m["start"]} for m in j.get("marks", []) if "start" in m]),
        "mark_types_shown": j.get("mark_types_shown", []),
        "types_asserted_without_form": [{"type": t["type"], "cue": t.get("indice")} for t in ex.get("types_affirmes_sans_forme", [])],
        "types_asserted_absent": ex.get("absences_affirmees", []),
        "point_of_view_cues": ex.get("indices_de_point_de_vue", []),
        "effects": ex.get("effets_expert", []), "rules": rules,
        "reasoning": [s for s in ex.get("raisonnement_expert", [])], "expert_answer": ex.get("reponse_expert") or None,
        "conversion_notes": notes.get(legacy, []) if legacy else [],
    }
    # marques sans décalage : jamais dans les données de peuplement, on les signale
    nostart = [m for m in j.get("marks", []) if "start" not in m]
    if nostart: raise SystemExit(f"{eid}: marque sans décalage {nostart}")
    p = os.path.join(OUT, "examples", DIR[w]); os.makedirs(p, exist_ok=True)
    json.dump(rec, open(os.path.join(p, eid + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1); open(os.path.join(p, eid + ".json"), "a").write("\n")
    index.append({"id": eid, "legacy_number": rec["legacy_number"] or "", "work": w, "page": rec["page"] or "", "verdict": verdict, "non_fid_type": nf or "",
                  "speaker": rec["speaker"] or "", "units": len(units), "fid_units": sum(1 for u in units if u["label"] in ("DIL", "DIL_AMBIGUOUS")), "marks": len(rec["marks"])})
with open(os.path.join(OUT, "index.csv"), "w", encoding="utf-8", newline="") as f:
    wr = csv.DictWriter(f, list(index[0].keys()), lineterminator="\n"); wr.writeheader(); wr.writerows(index)
with open(os.path.join(OUT, "not_converted.csv"), "w", encoding="utf-8", newline="") as f:
    wr = csv.writer(f, lineterminator="\n"); wr.writerow(["legacy_number", "reason"])
    for r in excluded: wr.writerow([r["exemple"].replace("ex", ""), r["message"]])
os.makedirs(os.path.join(OUT, "vocabulary"), exist_ok=True)
voc = json.load(open(os.path.join(ROOT, "outils", "vocabulaires.json"), encoding="utf-8"))
keep = ("id", "label_en", "label_fr", "definition_en", "definition", "polarity", "example")
json.dump({"mark_types": [{k: m[k] for k in keep if k in m} for m in voc["mark_types"]],
           "polarity": voc["polarity_fr"]}, open(os.path.join(OUT, "vocabulary", "mark_types.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump({"unit_labels": voc["labels"]}, open(os.path.join(OUT, "vocabulary", "unit_labels.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump({"segmenter": data.get("segmenteur")}, open(os.path.join(OUT, "segmenter.json"), "w"), indent=1)
print(f"{len(index)} exemples écrits dans {OUT} :", dict(count))
