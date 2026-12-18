#!/usr/bin/env python3
"""Validate examples/**/*.json: JSON Schema first, then consistency rules that a schema cannot express.
Exit code 0 if everything passes, 1 otherwise; problems are printed as 'file: rule'.
Usage: python3 tools/validate_annotations.py [annotations_dir]   (default: the folder above tools/)
"""
import sys, os, re, glob, json, hashlib, collections
from jsonschema import Draft202012Validator
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
base = sys.argv[1] if len(sys.argv) > 1 else ROOT
schema = json.load(open(os.path.join(base, "schema", "annotation.schema.json"), encoding="utf-8")); V = Draft202012Validator(schema)
MARKS = {m["id"] for m in json.load(open(os.path.join(base, "vocabulary", "mark_types.json"), encoding="utf-8"))["mark_types"]}
def key(s): return re.sub(r"[^a-z]", "", re.sub(r"[éèêë]", "e", re.sub(r"[àâ]", "a", s.lower().replace("’", "").replace("'", ""))))
def norm(t): return "".join((c.lower() if len(c.lower()) == 1 else c) if c not in "’ʼ`" else "'" for c in t)   # même règle que populate.py
FID = ("DIL", "DIL_AMBIGUOUS"); problems = []; ids = collections.Counter(); legacy = collections.Counter(); n = 0
files = sorted(glob.glob(os.path.join(base, "examples", "*", "*.json")))
for fn in files:
    n += 1; name = os.path.relpath(fn, base)
    def bad(msg): problems.append(f"{name}: {msg}")
    r = json.load(open(fn, encoding="utf-8"))
    for e in V.iter_errors(r): bad("schema: " + e.message[:150] + (" @ " + "/".join(map(str, e.path)) if e.path else ""))
    if any("schema:" in p for p in problems if p.startswith(name)): continue
    t = r["text"]; ids[r["id"]] += 1
    if r.get("legacy_number"): legacy[(r["work"], r["legacy_number"])] += 1
    if os.path.basename(fn) != r["id"] + ".json": bad("file name differs from the identifier")
    if r["id"][0] != {"Germinal": "G", "LAssommoir": "A", "LaBeteHumaine": "B"}[r["work"]]: bad("identifier prefix does not match the work")
    if os.path.basename(os.path.dirname(fn)) != r["work"].lower(): bad("file stored in another work's folder")
    if r["paragraph_id"] != f'{r["work"]}_X{hashlib.sha256(t.encode("utf-8")).hexdigest()[:8]}': bad("paragraph_id is not work + SHA-256 prefix of the text")
    U = r["units"]
    if [u["n"] for u in U] != list(range(len(U))): bad("unit numbers are not consecutive from 0")
    prev = 0
    for u in U:
        if t[u["char_start"]:u["char_end"]] != u["text"]: bad(f"unit {u['n']} differs from the text slice")
        if u["char_start"] < prev: bad(f"unit {u['n']} overlaps the previous one")
        prev = u["char_end"]
    labs = [u["label"] for u in U]; v = r["verdict"]
    if v == "NO_FID":
        if r["non_fid_type"] is None: bad("NO_FID without non_fid_type")
        if r["delimitation"] is not None: bad("NO_FID with a delimitation")
        if any(l in FID for l in labs): bad("NO_FID with a unit labelled DIL")
        if r["speaker"]: bad("NO_FID with a speaker")
        if r["non_fid_type"] == "MIXED" and any(labs): bad("MIXED case: no unit should be labelled")
        if r["non_fid_type"] in ("NARRATION", "DIRECT", "INDIRECT") and any(l != r["non_fid_type"] for l in labs): bad("unit labels differ from non_fid_type")
    else:
        if r["non_fid_type"] is not None: bad("non_fid_type set although there is FID")
        if r["delimitation"] is None: bad("FID verdict without delimitation")
        want = "DIL" if v == "DIL" else "DIL_AMBIGUOUS"
        if not any(l == want for l in labs): bad(f"verdict {v} but no unit labelled {want}")
        if any(l in FID and l != want for l in labs): bad("DIL and DIL_AMBIGUOUS labels mixed")
        fidx = [u["n"] for u in U if u["label"] in FID]
        if fidx != list(range(fidx[0], fidx[-1] + 1)) if fidx else False: bad("FID units are not consecutive")
        if r["delimitation"]:
            k = key(t); a, b = key(r["delimitation"]["start"]), key(r["delimitation"]["end"])
            if not a or a not in k: bad("delimitation start not found in the text")
            elif not b or b not in k: bad("delimitation end not found in the text")
            elif k.find(a) > k.rfind(b): bad("delimitation end precedes its start")
        if r["introducer_unit"] is not None and fidx and r["introducer_unit"] >= fidx[0]: bad("introducer unit is not before the passage")
    if r["introducer_unit"] is not None and not (0 <= r["introducer_unit"] < len(U)): bad("introducer unit does not exist")
    for m in r["marks"]:
        if m["type"] not in MARKS: bad(f"unknown mark type: {m['type']}"); continue
        if not (0 <= m["unit"] < len(U)): bad(f"mark '{m['form']}': unit does not exist"); continue
        u = U[m["unit"]]; s0, e0 = m["char_start"], m["char_start"] + len(m["form"])
        if not (u["char_start"] <= s0 and e0 <= u["char_end"]): bad(f"mark '{m['form']}' lies outside unit {m['unit']}")
        elif norm(t[s0:e0]) != norm(m["form"]): bad(f"mark '{m['form']}' differs from the text at offset {s0}")
    for ty in r["mark_types_shown"]:
        if ty not in MARKS: bad(f"unknown asserted type: {ty}")
    if len({(m["unit"], m["type"], m["char_start"], m["form"]) for m in r["marks"]}) != len(r["marks"]): bad("duplicate mark")
for i, c in ids.items():
    if c > 1: problems.append(f"duplicate identifier: {i}")
for k, c in legacy.items():
    if c > 1: problems.append(f"duplicate legacy number: {k}")
print(f"{n} files checked, {len(problems)} problem(s)")
for p in problems: print(" -", p)
sys.exit(1 if problems else 0)
