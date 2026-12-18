#!/usr/bin/env python3
"""Merge examples/**/*.json into ONE file in the input format of the KG population script (populate.py).
Usage: python3 tools/examples_to_population_input.py [annotations_dir] [output.json]
Speaker names can then be unified with a character table before population (see README).
"""
import sys, os, glob, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
base = sys.argv[1] if len(sys.argv) > 1 else ROOT
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "population_input.json")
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
print(f"{len(items)} examples -> {out}")
