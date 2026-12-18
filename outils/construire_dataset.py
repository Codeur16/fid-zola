#!/usr/bin/env python3
"""Construit les datasets de fine-tuning (sans CoT / CoT hybride / CoT « KG seul ») à partir du KG et des annotations expertes.

Tâche : détecter et localiser le DIL dans un paragraphe découpé en propositions numérotées (les paragraphes sans DIL sont des exemples négatifs).
Cible : {"contains_fid", "fid_units", "certainty", "speaker"} ; certainty et speaker valent null s'il n'y a pas de DIL.

Trois variantes, mêmes questions, même réponse JSON finale :
  nocot   : l'assistant répond le JSON seul ;
  cot_kg  : raisonnement GÉNÉRÉ à partir du seul KG : Faits (marques localisées, types affirmés, introducteur), Règles (du guide et fouillées), Conclusion ;
  cot     : comme cot_kg, avec en plus la section « Raisonnement » écrite par l'expert (copiée telle quelle, aucune reformulation).
Règles : les règles du guide (a priori, fixes) ; les règles fouillées par AMIE sont refouillées ICI sur les seuls passages du découpage train
  (identifiants MT01…), pour que dev et test ne servent pas à choisir les règles citées. Les règles fouillées du KG (M01…, tous les passages experts) ne sont pas utilisées.
Découpage : par œuvre, en groupes (œuvre, page) jamais séparés, tirage fixé par SEED. Dev et test ne contiennent que des exemples experts.
La provenance (source) figure dans les fichiers du dataset, jamais dans le KG."""
import os, re, sys, json, csv, random, collections
from rdflib import Graph, Namespace, RDF, RDFS
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "outils"))
import fouiller_regles as FR, fouiller_banque as FB
FID = Namespace("https://w3id.org/fid-zola/ontology#"); SEED = 20261211
OUT = os.path.join(ROOT, "dataset")
EXPERT = {"kg": os.path.join(ROOT, "kg", "fid_kg.nt"), "extras": os.path.join(ROOT, "donnees_fusion_358", "annotations_expertes_extras.json"), "source": "expert"}
SYSTEM = ("You detect free indirect discourse (discours indirect libre, DIL) in French literary text. The paragraph is split into numbered units (numbering starts at 0). "
          "Answer with a JSON object: contains_fid (true/false), fid_units (list of unit numbers that are free indirect discourse, empty if none), "
          "certainty (\"certain\" or \"ambiguous\", null if there is no free indirect discourse), speaker (name of the character whose voice is heard, or null).")
SYSTEM_COT = SYSTEM + (" First write your reasoning in French, as an annotator would: Faits (what the paragraph contains), Raisonnement (the cues one by one), Règles appliquées (rules of the form 'Si… alors…'), "
                       "Effets (voices and style effects), Conclusion, then a final paragraph 'Raisonnement final' in plain language. Then leave a blank line, write \"Answer:\" and the JSON object.")
SYSTEM_COT_KG = SYSTEM + " First write your reasoning in French, in three parts (Faits, Règles, Conclusion), then a blank line, then \"Answer:\" followed by the JSON object."
QDASH = re.compile(r"[«»“”]|(^|\n)\s*[—–-]\s")
DISC_FR = {"FreeIndirectDiscourse": "discours indirect libre", "DirectDiscourse": "discours direct", "IndirectDiscourse": "discours indirect"}
LAB_CONC = {"DIL": "FreeIndirectDiscourse", "DIRECT": "DirectDiscourse", "INDIRECT": "IndirectDiscourse"}
NEG_FR = {"NARRATION": "le paragraphe est du récit pris en charge par le narrateur", "DIRECT": "le paragraphe relève du discours direct", "INDIRECT": "le paragraphe relève du discours indirect",
          "MIXTE": "le paragraphe mêle récit et discours rapporté sans DIL"}
LIB_FR = {"G01": "verbe de parole ou de pensée + deux-points, sans guillemets", "G02": "verbe de parole qui résume, suivi de phrases non subordonnées", "G03": "deux-points sans guillemets ni tirets",
          "G04": "verbe d'attitude ou d'affect qui introduit une pensée", "G05": "interjection, sans introducteur", "G06": "exclamation, sans introducteur", "G07": "question, sans introducteur",
          "G08": "raisonnement au conditionnel, sans introducteur", "G09": "temps et personnes transposés, rien d'autre", "G11": "verbe de parole en incise, sans guillemets",
          "G12": "lexique familier ou oral du personnage", "G13": "connecteur argumentatif du raisonnement du personnage", "G14": "pronom « on » pour le personnage ou le groupe",
          "G15": "déictique vu depuis le personnage", "G16": "aucune marque d'oralité, d'interrogation ou d'exclamation"}
NEEDS_STATEMENT = {"QuoteOrDash", "SubordinatingSpeechVerb", "SpeechOrThoughtVerb", "Colon"}   # absence non observable dans le KG seul

def charger(src):
    g = Graph(); g.parse(src["kg"], format="nt")
    return g, json.load(open(src["extras"], encoding="utf-8"))
def nm(x): return str(x).split("#")[-1].split("/")[-1]
def rank(g, u): return int(g.value(u, FID.rank))
def types_label(g): return {nm(t): str(l) for t, l in g.subject_objects(RDFS.label) if (t, RDF.type, FID.MarkType) in g and getattr(l, "language", None) == "fr"}
def pid_de(para): return str(para).split("/paragraph/")[-1]

def faits(g, para):
    units = sorted(g.objects(para, FID.hasUnit), key=lambda u: rank(g, u)); texts = [str(g.value(u, FID.text)) for u in units]
    P = []
    for p in sorted(g.objects(para, FID.hasPassage), key=lambda p: int(g.value(p, FID.rank))):
        cov = sorted(rank(g, u) for u in g.objects(p, FID.coversUnit)); intro = g.value(p, FID.introducedBy)
        marks = sorted(({"unit": rank(g, g.value(m, FID.inUnit)), "type": nm(g.value(m, FID.markType)), "form": str(g.value(m, FID.form)), "start": int(g.value(m, FID.charStart))} for m in g.objects(p, FID.hasMark)), key=lambda m: (m["unit"], m["start"]))
        spk = g.value(p, FID.speaker); d = nm(g.value(p, FID.discourseType))
        P.append({"iri": p, "disc": d, "units": cov, "certainty": "ambiguous" if g.value(p, FID.certainty) == FID.Ambiguous else "certain",
                  "introducer": rank(g, intro) if intro is not None else None, "marks": marks, "shown": sorted(nm(t) for t in g.objects(p, FID.showsMarkType)),
                  "speaker": str(g.value(spk, RDFS.label)) if spk is not None else None})
    return units, texts, P

def regles_guide(g):
    """règles du guide qui se déclenchent sur chaque passage (même motif que la requête Q7)"""
    q = """PREFIX fid: <https://w3id.org/fid-zola/ontology#> SELECT ?rule ?p WHERE { ?rule a fid:GuideRule ; fid:concludes ?x . ?p a fid:Passage .
      FILTER NOT EXISTS { ?rule fid:requiresMarkType ?req . FILTER NOT EXISTS { ?p (fid:hasMark/fid:markType | fid:showsMarkType) ?req } }
      FILTER NOT EXISTS { ?rule fid:excludesMarkType ?ex . ?p (fid:hasMark/fid:markType | fid:showsMarkType) ?ex } }"""
    fired = collections.defaultdict(set)
    for r, p in g.query(q): fired[p].add(nm(r))
    info = {}
    for r in g.subjects(RDF.type, FID.GuideRule):
        info[nm(r)] = {"id": nm(r), "label": LIB_FR[nm(r)], "req": sorted(nm(x) for x in g.objects(r, FID.requiresMarkType)),
                       "exc": sorted(nm(x) for x in g.objects(r, FID.excludesMarkType)), "cert": nm(g.value(r, FID.concludesCertainty)) if g.value(r, FID.concludesCertainty) else None,
                       "concl": "DIL"}
    return fired, info

def types_localises(p): return {m["type"] for m in p["marks"]}
def etiquette(p): return {"FreeIndirectDiscourse": "DIL", "DirectDiscourse": "DIRECT", "IndirectDiscourse": "INDIRECT"}[p["disc"]]

def raisonnement(p, texts, ext, labels, info, fired_g, mined, expert_steps):
    """retourne (Faits, Règles, citées) pour UN passage"""
    U = lambda k: f"unité {k}"; types_p = types_localises(p) | set(p["shown"])
    facts = []; gold = etiquette(p)
    head = f"Passage ({DISC_FR[p['disc']]}) : " + (f"{U(p['units'][0])}" if p["units"][0] == p["units"][-1] else f"unités {p['units'][0]}–{p['units'][-1]}") + "."
    facts.append(head)
    if p["introducer"] is not None:
        im = [m for m in p["marks"] if m["unit"] == p["introducer"]]
        facts.append(f"{U(p['introducer']).capitalize()} précède le passage et l'introduit (" + ("; ".join(f"{labels[m['type']]} «{m['form']}»" for m in im) or "unité introductrice") + ").")
    inside = [m for m in p["marks"] if m["unit"] in p["units"]]
    if inside: facts.append("Marques dans le passage : " + " ; ".join(f"{U(m['unit'])} {labels[m['type']]} «{m['form']}»" for m in inside[:6]) + (" ; …" if len(inside) > 6 else "") + ".")
    if p["shown"]: facts.append("Vrai de tout le passage : " + ", ".join(labels[t] for t in p["shown"]) + ".")
    if gold == "DIL":
        stated = set(ext.get("absences_affirmees", [])); region = " ".join(texts[k] for k in sorted(set(p["units"]) | ({p["introducer"]} if p["introducer"] is not None else set())))
        if not QDASH.search(region): stated.add("QuoteOrDash")
        ab = [t for t in ("QuoteOrDash", "SubordinatingSpeechVerb", "SpeechOrThoughtVerb", "Colon") if t in stated and t not in types_p]
        if ab: facts.append("Absents : " + ", ".join(labels[t] for t in ab) + ".")
    else: stated = set(ext.get("absences_affirmees", []))
    pour, contre, cited = [], [], []
    for rid in sorted(fired_g.get(p["iri"], [])):
        i = info[rid]
        if not all(t in stated or t not in NEEDS_STATEMENT for t in i["exc"] if t in NEEDS_STATEMENT): continue
        txt = f"{rid} ({i['label']})"
        (pour if i["concl"] == gold else contre).append(txt); cited.append(rid)
    tl = types_localises(p)
    tires = [r for r in mined if set(r["types"]) <= tl and not (set(r["exclut"]) & tl)]
    # les règles AMIE sont toutes citées ; de la banque (centaines de règles redondantes) on ne cite que les plus sûres : 3 qui soutiennent, 2 qui pointent ailleurs
    gardees = [r for r in tires if not r["banque"]]; bq = sorted((r for r in tires if r["banque"]), key=lambda r: (-r["confidence"], -r["support"], r["id"]))
    vus = {(frozenset(r["types"]), r["conclut"]) for r in gardees}   # une règle de la banque n'est citée que si elle apporte un autre jeu de types que ceux déjà cités
    for lab_ok, nmax in ((True, 3), (False, 2)):
        k = 0
        for r in bq:
            if (r["conclut"] == gold) != lab_ok or k >= nmax or (frozenset(r["types"]), r["conclut"]) in vus: continue
            gardees.append(r); vus.add((frozenset(r["types"]), r["conclut"])); k += 1
    for r in gardees:
        cond = " + ".join(labels[t] for t in r["types"]) + "".join(f", sans {labels[t]}" for t in r["exclut"])
        txt = f"{r['id']} (règle fouillée sur train : {cond} ⇒ {DISC_FR[LAB_CONC[r['conclut']]]}, {r['support']} cas sur {r['body_size']})"
        (pour if r["conclut"] == gold else contre).append(txt); cited.append(r["id"])
    rules = []
    if pour: rules.append("Règles qui soutiennent cette lecture : " + " ; ".join(pour) + ".")
    if contre: rules.append("Règles qui pointent ailleurs : " + " ; ".join(contre) + ".")
    return facts, rules, cited

def construire_source(src, mined_par_split=None, split=None, regles_cache={}):
    g, extras = charger(src); labels = types_label(g); fired, info = regles_guide(g)
    recs = []
    for para in sorted(g.subjects(RDF.type, FID.Paragraph), key=str):
        pid = pid_de(para); ext = extras[pid]; work = nm(g.value(para, FID.inWork))
        units, texts, P = faits(g, para)
        text = str(g.value(para, FID.text)); fid_p = [p for p in P if p["disc"] == "FreeIndirectDiscourse"]
        page = re.match(r"^\s*(\d+)", ext["page"] or "")
        recs.append({"id": pid, "source": src["source"], "work": work, "page": ext["page"], "grp": (work, page.group(1) if page else (ext["page"] or pid)),
                     "texts": texts, "P": P, "ext": ext, "labels": labels, "info": info, "fired": fired})
    return recs

def cible(r):
    fid = [p for p in r["P"] if p["disc"] == "FreeIndirectDiscourse"]
    if not fid: return {"contains_fid": False, "fid_units": [], "certainty": None, "speaker": None}
    cert = "ambiguous" if any(p["certainty"] == "ambiguous" for p in fid) else "certain"
    return {"contains_fid": True, "fid_units": sorted({k for p in fid for k in p["units"]}), "certainty": cert, "speaker": next((p["speaker"] for p in fid if p["speaker"]), None)}

def regrouper(recs):
    """réunit dans un même groupe les paragraphes qui partagent une séquence de 8 mots (extraits qui se recouvrent) : ils ne sont jamais séparés"""
    parent = {r["grp"]: r["grp"] for r in recs}
    def find(x):
        while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
        return x
    seen = {}
    for r in sorted(recs, key=lambda r: r["id"]):
        w = re.findall(r"\w+", " ".join(r["texts"]).lower())
        for sh in {" ".join(w[i:i + 8]) for i in range(len(w) - 7)}:
            if sh in seen and seen[sh] != r["grp"]: parent[find(r["grp"])] = find(seen[sh])
            seen.setdefault(sh, r["grp"])
    for r in recs: r["grp"] = find(r["grp"])

def decouper(recs):
    regrouper(recs); rnd = random.Random(SEED); split = {}
    for work in sorted({r["work"] for r in recs}):
        grps = sorted({r["grp"] for r in recs if r["work"] == work}, key=lambda x: (x[1],)); rnd.shuffle(grps)
        n = len(grps); n_test = max(1, round(n * 0.2)) if n >= 3 else 0; n_dev = max(1, round(n * 0.1)) if n >= 6 else 0
        for i, gk in enumerate(grps): split[gk] = "test" if i < n_test else "dev" if i < n_test + n_dev else "train"
    return {r["id"]: split[r["grp"]] for r in recs}

def regles_train(recs, sp, outdir):
    """règles AMIE refouillées sur les seuls passages du découpage train ; identifiants MT01…"""
    P = {}
    for r in recs:
        if sp[r["id"]] != "train": continue
        for k, p in enumerate(r["P"]): P[f"{r['id']}_{k}"] = (etiquette(p), frozenset(types_localises(p)))
    sel, toutes, eff = FR.fouiller(P, outdir, mins=3, minc=0.7, maxad=4)
    for r in sel: r["id"] = "MT" + r["id"][1:]; r["exclut"] = []; r["banque"] = False
    # banque exhaustive (types présents et absents), refouillée sur train seul : ids BT0001…
    bank = FB.fouiller_banque({k: (l, set(T)) for k, (l, T) in P.items()}, 3, 5, 0.85)
    for r in bank: r["id"] = "BT" + r["id"][1:]; r["types"] = r["requiert"]; r["banque"] = True
    return sel + bank, eff

def cot_texte(r, mined, avec_expert):
    labels, info, fired, ext = r["labels"], r["info"], r["fired"], r["ext"]
    lines = ["Faits :"]; rules = []; cited = []
    if not r["P"]: lines.append("- Aucun passage de discours rapporté n'est annoté dans ce paragraphe.")
    for p in r["P"]:
        f, ru, c = raisonnement(p, r["texts"], ext, labels, info, fired, mined, None)
        lines += ["- " + x for x in f]; rules += ru; cited += c
    sections = ["\n".join(lines)]
    if avec_expert and ext["raisonnement_expert"]:
        steps = [re.sub(r"\s*R\d(?:\s*(?:et|,)\s*R\d)*\s+s[’']appliquent?\.", "", s).strip() for s in ext["raisonnement_expert"]]
        sections.append("Raisonnement :\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1)))
    sections.append("Règles :\n" + ("\n".join("- " + x for x in rules) if rules else "- Aucune règle ne s'applique ; la lecture repose sur les marques annotées."))
    t = cible(r); fid = [p for p in r["P"] if p["disc"] == "FreeIndirectDiscourse"]
    if fid:
        parts = []
        for p in fid:
            k0, k1 = p["units"][0], p["units"][-1]
            parts.append(f"{'unité ' + str(k0) if k0 == k1 else 'unités ' + str(k0) + '–' + str(k1)} : discours indirect libre ({'ambigu' if p['certainty'] == 'ambiguous' else 'certain'})" + (f", voix {'d’' if p['speaker'][0] in 'AEIOUYÀÂÉÈÊÎÔÛH' else 'de '}{p['speaker']}" if p["speaker"] else ""))
        concl = "Conclusion : " + " ; ".join(parts) + "."
    else:
        concl = "Conclusion : aucune unité n'est du discours indirect libre ; " + NEG_FR.get((ext["type_reponse"] or "").split(":")[-1], "le DIL est absent") + "."
    sections.append(concl)
    return "\n\n".join(sections), sorted(set(cited))

def _phrase(t):
    t = re.sub(r"\s+", " ", (t or "").strip())
    if not t: return ""
    t = t[0].upper() + t[1:]
    return t if t[-1] in ".!?…»" else t + "."

def _regle_expert(x):
    x = re.sub(r"^\s*(?:R[èe]gle\s*|R)(\d+)\s*[:.]?\s*", lambda m: f"R{m.group(1)} : ", x.strip()); return x

def _liste(items):
    items = [i for i in items if i]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " et " + items[-1] if items else ""

def cot_expert_texte(r, mined):
    """CoT rédigé comme ceux des experts : Faits, Raisonnement indice par indice, Règles appliquées, Effets, Conclusion, puis Raisonnement final en langage naturel.
    Le texte des experts (raisonnement, règles « Si… alors… », effets, phrase de réponse) est repris tel qu'ils l'ont écrit ; les Faits, les règles du guide et fouillées,
    la Conclusion et les liaisons du Raisonnement final sont composés par code à partir du KG."""
    ext, labels = r["ext"], r["labels"]
    base, cited = cot_texte(r, mined, False)                       # Faits, Règles (guide + fouillées), Conclusion : déjà calculés à partir du KG
    parts = base.split("\n\n"); faits = parts[0]; regles_kg = [x for x in parts if x.startswith("Règles :")][0][len("Règles :\n"):]; concl = [x for x in parts if x.startswith("Conclusion")][0]
    out = [faits]
    steps = [_phrase(re.sub(r"\s*R\d(?:\s*(?:et|,)\s*R\d)*\s+s[’']appliquent?\.", "", st).strip()) for st in (ext.get("raisonnement_expert") or [])]
    if steps: out.append("Raisonnement (les indices, un à un) :\n" + "\n".join(f"{i}. {st}" for i, st in enumerate(steps, 1)))
    ef = list(ext.get("effets_expert") or [])
    regles_e = [_phrase(_regle_expert(x)) for x in (ext.get("regles_expert") or [])] or [_phrase(_regle_expert(e)) for e in ef if re.match(r"^(R\d|R[èe]gle \d)", e)]
    effets = [e.strip() for e in ef if not re.match(r"^(R\d|R[èe]gle \d)", e) and "gles négatives" not in e and "gles negatives" not in e]
    rl = ["Règles appliquées :"] + [f"- {x}" for x in regles_e]
    if "Aucune règle ne s'applique" not in regles_kg: rl += ["- Dans le guide et sur les passages d'entraînement :"] + ["  " + l for l in regles_kg.splitlines()]
    if len(rl) > 1: out.append("\n".join(rl))
    if effets: out.append("Effets :\n" + "\n".join(f"- {e}" for e in effets))
    out.append(concl)
    # Raisonnement final, en langage naturel : l'explication de l'expert est reprise, sans sa formule d'ouverture (déjà dite dans la Conclusion)
    t = cible(r); fid = [p for p in r["P"] if p["disc"] == "FreeIndirectDiscourse"]
    brut = re.sub(r"\s+", " ", (ext.get("reponse_expert") or "").strip())
    brut = re.sub(r"^(?:oui|non)\s*[,.:]?\s*", "", brut, flags=re.I)
    brut = re.sub(r"^(?:ce passage\s+)?(?:rel[èe]ve\s+du\s+DIL|DIL(?:\s+ambigu)?(?:\s+de\s+«[^»]*»\s+à\s+«[^»]*»)?|pas\s+de\s+DIL|ce\s+n[’']est\s+pas\s+du\s+DIL)\s*[.:;,]?\s*", "", brut, flags=re.I)
    expl = _phrase(brut) if len(brut) > 12 else ""
    seen = []; ind = []
    for p in (fid or r["P"]):
        for m in p["marks"]:
            if m["unit"] in p["units"] and m["type"] not in seen and len(seen) < 3: seen.append(m["type"]); ind.append(labels[m["type"]] if "«" in labels[m["type"]] else f"{labels[m['type']]} «{m['form']}»")
    def ou(p):
        a, b = p["units"][0], p["units"][-1]
        return f"l'unité {a}" if a == b else (f"les unités {a} et {b}" if b == a + 1 else f"les unités {a} à {b}")
    sent = []
    if fid:
        amb = any(p["certainty"] == "ambiguous" for p in fid)
        loc = " ainsi que ".join(ou(p) for p in fid); pl = len(fid) > 1 or fid[0]["units"][0] != fid[0]["units"][-1]
        sent.append(f"Je retiens {loc} comme discours indirect libre{' (lecture ambiguë)' if amb else ''}" + (f", dans la voix {'d’' if t['speaker'][0] in 'AEIOUYÀÂÉÈÊÎÔÛH' else 'de '}{t['speaker']}" if t["speaker"] else "") + ".")
        if expl: sent.append(expl)
        if ind: sent.append("Je m'appuie d'abord sur ces marques : " + " ; ".join(ind) + ".")
        if regles_e: sent.append("Cette lecture respecte " + (f"les règles R1 à R{len(regles_e)}" if len(regles_e) > 1 else "la règle R1") + " énoncées plus haut.")
        if effets: sent.append("Effets relevés : " + " ; ".join(e.rstrip(".") for e in effets) + ".")
    else:
        sent.append("Je ne retiens aucune unité comme discours indirect libre" + ("." if expl else " : " + NEG_FR.get((ext["type_reponse"] or "").split(":")[-1], "le DIL est absent") + "."))
        if expl: sent.append(expl)
        if ind: sent.append("Marques relevées : " + " ; ".join(ind) + ".")
        if regles_e: sent.append("Cela correspond " + (f"aux règles R1 à R{len(regles_e)}" if len(regles_e) > 1 else "à la règle R1") + " énoncées plus haut.")
    out.append("Raisonnement final :\n" + " ".join(sent))
    return "\n\n".join(out), cited

def ecrire(recs, sp, mined, outdir, variants=("nocot", "cot_kg", "cot"), splits=("train", "dev", "test"), silver=False):
    for v in variants:
        d = outdir if silver else os.path.join(outdir, v)
        os.makedirs(d, exist_ok=True)
        for s in splits:
            fn = os.path.join(d, f"{v}.jsonl" if silver else f"{s}.jsonl")
            with open(fn, "w", encoding="utf-8") as f:
                for r in sorted((r for r in recs if sp[r["id"]] == s), key=lambda r: r["id"]):
                    js = json.dumps(cible(r), ensure_ascii=False); user = "Paragraph:\n" + "\n".join(f"[{k}] {t}" for k, t in enumerate(r["texts"]))
                    if v == "nocot": sysm, ans = SYSTEM, js
                    else:
                        cot, _ = cot_expert_texte(r, mined) if v == "cot" else cot_texte(r, mined, False); sysm = SYSTEM_COT if v == "cot" else SYSTEM_COT_KG; ans = cot + "\n\nAnswer: " + js
                    f.write(json.dumps({"id": r["id"], "source": r["source"], "messages": [{"role": "system", "content": sysm}, {"role": "user", "content": user}, {"role": "assistant", "content": ans}]}, ensure_ascii=False) + "\n")

def construire():
    recs = construire_source(EXPERT); sp = decouper(recs)
    mined, eff = regles_train(recs, sp, os.path.join(OUT, "regles_train"))
    return recs, sp, mined, eff

def main():
    recs, sp, mined, eff = construire(); ia = []
    ecrire(recs, sp, mined, OUT)
    with open(os.path.join(OUT, "regles_train.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["id", "conclut", "requiert", "support", "corps", "confiance", "couverture_tete", "gain"])
        for r in mined: w.writerow([r["id"], r["conclut"], "+".join(r["types"]) + "".join(" − " + t for t in r["exclut"]), r["support"], r["body_size"], round(r["confidence"], 3), round(r["head_coverage"], 3), round(r["lift"], 2)])
    with open(os.path.join(OUT, "index.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["id", "source", "split", "work", "page", "n_units", "contains_fid", "n_fid_units", "certainty", "type_reponse_expert", "rules_cited", "cot_kg_words", "expert_reasoning"])
        for r in sorted(recs, key=lambda r: (sp[r["id"]], r["id"])) + sorted(ia, key=lambda r: r["id"]):
            t = cible(r); cot, c = cot_texte(r, mined, False); s = sp.get(r["id"], "silver_train")
            w.writerow([r["id"], r["source"], s, r["work"], r["page"], len(r["texts"]), t["contains_fid"], len(t["fid_units"]), t["certainty"] or "", r["ext"]["type_reponse"], " ".join(c), len(cot.split()), "oui" if r["ext"]["raisonnement_expert"] else "non"])
    with open(os.path.join(OUT, "reference_expert.jsonl"), "w", encoding="utf-8") as f:
        for r in sorted(recs, key=lambda r: r["id"]): f.write(json.dumps({"id": r["id"], "split": sp[r["id"]], "reponse_expert": r["ext"]["reponse_expert"], "raisonnement_expert": r["ext"]["raisonnement_expert"], "regles_expert": r["ext"]["regles_expert"], "effets_expert": r["ext"]["effets_expert"]}, ensure_ascii=False) + "\n")
    c = collections.Counter(sp.values()); neg = collections.Counter((sp[r["id"]], cible(r)["contains_fid"]) for r in recs)
    print("exemples experts :", len(recs), dict(c)); print("positifs/négatifs par découpage :", dict(sorted(neg.items())))
    print("par œuvre :", dict(sorted(collections.Counter((sp[r["id"]], r["work"]) for r in recs).items())))
    print("règles fouillées sur train :", len(mined), dict(eff))
    for r in mined[:0]: pass
if __name__ == "__main__": main()
