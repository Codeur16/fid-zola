#!/usr/bin/env python3
"""Valide annotations/examples/**/*.json : schéma JSON, puis règles de cohérence (le schéma seul ne les voit pas).
Sortie : code 0 si tout passe, 1 sinon ; la liste des problèmes est imprimée (fichier : règle).
Usage : python3 outils/valider_annotations.py [annotations/]
"""
import sys, os, re, glob, json, hashlib, collections
from jsonschema import Draft202012Validator
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
base = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "annotations")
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
    for e in V.iter_errors(r): bad("schéma : " + e.message[:150] + (" @ " + "/".join(map(str, e.path)) if e.path else ""))
    if any("schéma" in p for p in problems if p.startswith(name)): continue
    t = r["text"]; ids[r["id"]] += 1
    if r.get("legacy_number"): legacy[(r["work"], r["legacy_number"])] += 1
    if os.path.basename(fn) != r["id"] + ".json": bad("le nom du fichier n'est pas l'identifiant")
    if r["id"][0] != {"Germinal": "G", "LAssommoir": "A", "LaBeteHumaine": "B"}[r["work"]]: bad("préfixe d'identifiant ≠ œuvre")
    if os.path.basename(os.path.dirname(fn)) != r["work"].lower(): bad("fichier rangé dans le dossier d'une autre œuvre")
    if r["paragraph_id"] != f'{r["work"]}_X{hashlib.sha256(t.encode("utf-8")).hexdigest()[:8]}': bad("paragraph_id ≠ œuvre + empreinte du texte")
    U = r["units"]
    if [u["n"] for u in U] != list(range(len(U))): bad("numéros de propositions non consécutifs depuis 0")
    prev = 0
    for u in U:
        if t[u["char_start"]:u["char_end"]] != u["text"]: bad(f"proposition {u['n']} ≠ tranche du texte")
        if u["char_start"] < prev: bad(f"proposition {u['n']} chevauche la précédente")
        prev = u["char_end"]
    labs = [u["label"] for u in U]; v = r["verdict"]
    if v == "NO_FID":
        if r["non_fid_type"] is None: bad("NO_FID sans non_fid_type")
        if r["delimitation"] is not None: bad("NO_FID avec délimitation")
        if any(l in FID for l in labs): bad("NO_FID avec une proposition étiquetée DIL")
        if r["speaker"]: bad("NO_FID avec locuteur")
        if r["non_fid_type"] == "MIXED" and any(labs): bad("cas mixte : aucune proposition ne devrait être étiquetée")
        if r["non_fid_type"] in ("NARRATION", "DIRECT", "INDIRECT") and any(l != r["non_fid_type"] for l in labs): bad("types de propositions ≠ non_fid_type")
    else:
        if r["non_fid_type"] is not None: bad("non_fid_type renseigné alors qu'il y a du DIL")
        if r["delimitation"] is None: bad("DIL sans délimitation")
        want = "DIL" if v == "DIL" else "DIL_AMBIGUOUS"
        if not any(l == want for l in labs): bad(f"verdict {v} mais aucune proposition étiquetée {want}")
        if any(l in FID and l != want for l in labs): bad("étiquettes DIL et DIL_AMBIGUOUS mélangées")
        fidx = [u["n"] for u in U if u["label"] in FID]
        if fidx != list(range(fidx[0], fidx[-1] + 1)) if fidx else False: bad("propositions de DIL non consécutives")
        if r["delimitation"]:
            k = key(t); a, b = key(r["delimitation"]["start"]), key(r["delimitation"]["end"])
            if not a or a not in k: bad("début de délimitation absent du texte")
            elif not b or b not in k: bad("fin de délimitation absente du texte")
            elif k.find(a) > k.rfind(b): bad("la fin de délimitation précède son début")
        if r["introducer_unit"] is not None and fidx and r["introducer_unit"] >= fidx[0]: bad("l'unité introductrice n'est pas avant le passage")
    if r["introducer_unit"] is not None and not (0 <= r["introducer_unit"] < len(U)): bad("unité introductrice inexistante")
    for m in r["marks"]:
        if m["type"] not in MARKS: bad(f"type de marque inconnu : {m['type']}"); continue
        if not (0 <= m["unit"] < len(U)): bad(f"marque « {m['form']} » : proposition inexistante"); continue
        u = U[m["unit"]]; s0, e0 = m["char_start"], m["char_start"] + len(m["form"])
        if not (u["char_start"] <= s0 and e0 <= u["char_end"]): bad(f"marque « {m['form']} » hors de sa proposition {m['unit']}")
        elif norm(t[s0:e0]) != norm(m["form"]): bad(f"marque « {m['form']} » ≠ texte à la position {s0}")
    for ty in r["mark_types_shown"]:
        if ty not in MARKS: bad(f"type affirmé inconnu : {ty}")
    if len({(m["unit"], m["type"], m["char_start"], m["form"]) for m in r["marks"]}) != len(r["marks"]): bad("marque en double")
for i, c in ids.items():
    if c > 1: problems.append(f"identifiant en double : {i}")
for k, c in legacy.items():
    if c > 1: problems.append(f"ancien numéro en double : {k}")
print(f"{n} fichiers examinés, {len(problems)} problème(s)")
for p in problems: print(" -", p)
sys.exit(1 if problems else 0)
