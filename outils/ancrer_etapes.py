#!/usr/bin/env python3
"""Ancrage des étapes d'un raisonnement dans le texte, les propositions, les marques et les types de marques.

Règle de conduite : la précision passe avant la couverture. Une étape n'est ancrée que si son extrait cité
est retrouvé SANS AMBIGUÏTÉ dans le paragraphe ; sinon elle reste sans lien et la raison est consignée.

Trois liens possibles pour une étape :
  1. un EXTRAIT : l'étape commence par un passage entre guillemets suivi de deux-points (« “Non, vrai” : ... »).
     Si l'extrait (ou chacun de ses fragments séparés par « … ») est retrouvé une seule fois dans le texte,
     on en tire l'empan (charStart, charEnd), les propositions qu'il recouvre (aboutUnit) et les marques annotées
     qu'il contient entièrement (citesMark).
  2. des TYPES DE MARQUES évoqués : un lexique français (« imparfait », « deux-points »...) appliqué à l'énoncé de l'étape,
     hors passages cités. Le lien dit que l'étape PARLE de ce type (présent ou absent), pas qu'il est présent dans le texte.
  3. rien : l'étape reste un texte libre.
Rien n'est déduit des règles : aucune étape ne cite un code de règle."""
import re

QUOTE_CHARS = "«»“”\""
OPEN = "[“\"«]"; CLOSE = "[”\"»]"
LEAD = re.compile(r"^\s*" + OPEN + r"\s*([^”\"»“«]+?)\s*" + CLOSE + r"\s*:")

def _canon(ch):
    return "'" if ch in "’‘`´" else ch.lower()

def norm_with_map(text):
    """Texte sans espaces ni guillemets, en minuscules, avec la position d'origine de chaque caractère gardé."""
    out, idx = [], []
    for i, ch in enumerate(text):
        if ch.isspace() or ch in QUOTE_CHARS: continue
        out.append(_canon(ch)); idx.append(i)
    return "".join(out), idx

def _strip_punct(s):
    return s.strip(" .,;:!?…-–—")

def fragments(quote):
    parts = re.split(r"…|\.{3}", quote)
    res = []
    for p in parts:
        n, _ = norm_with_map(p)
        n = n.strip(".,;:-–—")   # on garde « ! » et « ? » : ils font partie de la forme citée
        if n: res.append(n)
    return res

def _bords_ok(paragraph, idx, s, e):
    """L'occurrence [s, e) (positions dans le texte normalisé) commence et finit sur une limite de mot du texte d'origine."""
    a, b = idx[s], idx[e - 1] + 1
    return not (a > 0 and paragraph[a - 1].isalnum() and paragraph[a].isalnum()) and not (b < len(paragraph) and paragraph[b].isalnum() and paragraph[b - 1].isalnum())

def locate_quote(quote, paragraph):
    """Renvoie (début, fin, 'ok') ou (None, None, raison). Les fragments (séparés par « … ») doivent se suivre dans l'ordre."""
    frs = fragments(quote)
    if not frs: return None, None, "extrait vide"
    P, idx = norm_with_map(paragraph)
    starts = [m.start() for m in re.finditer(re.escape(frs[0]), P)]
    if not starts: return None, None, "extrait introuvable"
    envs = set()
    for s in starts:
        pos = s + len(frs[0]); end = pos; ok = True
        for f in frs[1:]:
            j = P.find(f, pos)
            if j < 0: ok = False; break
            pos = j + len(f); end = pos
        if ok and _bords_ok(paragraph, idx, s, end): envs.add((s, end))
    if not envs: return None, None, "extrait introuvable"
    if len(envs) > 1: return None, None, "extrait ambigu (plusieurs occurrences)"
    (s, e), = envs
    return idx[s], idx[e - 1] + 1, "ok"

def locate_pieces(quote, paragraph):
    """Pour une liste de mots isolés (« avait, mettait ») : chaque morceau doit avoir UNE seule occurrence, sur des limites de mot.
    Renvoie (liste d'empans, 'ok') ou (None, raison)."""
    pieces = [x for x in (norm_with_map(p)[0].strip(".,;:-–—") for p in re.split(r",", quote)) if x]
    if len(pieces) < 2: return None, "extrait introuvable"
    P, idx = norm_with_map(paragraph); spans = []
    for pc in pieces:
        occ = [(m.start(), m.end()) for m in re.finditer(re.escape(pc), P) if _bords_ok(paragraph, idx, m.start(), m.end())]
        if len(occ) != 1: return None, "extrait introuvable" if not occ else "extrait ambigu (plusieurs occurrences)"
        spans.append((idx[occ[0][0]], idx[occ[0][1] - 1] + 1))
    return spans, "ok"

# --- lexique : type de marque -> motifs (appliqués à l'énoncé sans les passages cités)
_SPEECH = r"verbes?\s+de\s+(?:parole|pensée|pensee)"
_SUB_AFTER = r"(?=[^.;]{0,30}?(?:\bque\b|\bsi\b|subordonn|discours indirect))"
LEXIQUE = {
    "SubordinatingSpeechVerb": [_SPEECH + _SUB_AFTER],
    "SpeechOrThoughtVerb": [_SPEECH + r"(?![^.;]{0,30}?(?:\bque\b|\bsi\b|subordonn|discours indirect))"],
    "AttitudeVerb": [r"verbes?\s+d['’](?:attitude|geste)", r"verbes?\s+de\s+geste"],
    "Colon": [r"deux[\s\-]*points"],
    "ThirdPerson": [r"\b3\s?(?:e|ème|eme|ᵉ|°)\s+personne", r"troisième\s+personne"],
    "Imperfect": [r"imparfait"],
    "Pluperfect": [r"plus[\s\-]*que[\s\-]*parfait"],
    "Conditional": [r"conditionnel"],
    "Question": [r"\bquestion", r"interrogati", r"interrogat"],
    "Exclamation": [r"exclamati", r"exclamat"],
    "WordSentence": [r"mots?[\s\-]*phrases?"],
    "Interjection": [r"interjection", r"\bjuron"],
    "Connector": [r"connecteurs?"],
    "FamiliarLexicon": [r"lexique", r"vocabulaire\s+(?:familier|populaire|du\s+personnage)", r"registre\s+(?:familier|populaire|oral)", r"\bfamilier", r"\bpopulaire", r"\bargot"],
    "Deictic": [r"d[ée]ictique"],
    "QuoteOrDash": [r"guillemets?", r"\btirets?\b"],
    "Incise": [r"\bincise"],
    "FirstSecondPerson": [r"\b1\s?(?:re|ère|ere|ᵉ|°)\s+personne", r"première\s+personne", r"\b2\s?(?:e|ème|eme|ᵉ|°)\s+personne", r"deuxième\s+personne", r"1re\s+ou\s+2e"],
    "SimplePast": [r"passé\s+simple"],
}
_PRON_ON = re.compile(r"pronom\s+[«“\"]?\s*on\s*[»”\"]?|[«“\"]\s*on\s*[»”\"]", re.I)
_QUOTED = re.compile(r"[“«\"][^”»\"]*[”»\"]")
_COMP = {t: [re.compile(p, re.I) for p in ps] for t, ps in LEXIQUE.items()}

def types_evoques(step_text):
    """Types de marques dont l'énoncé de l'étape parle (hors passages cités)."""
    found = set()
    if _PRON_ON.search(step_text): found.add("PronounOn")
    bare = _QUOTED.sub(" ", step_text)
    for t, pats in _COMP.items():
        if any(p.search(bare) for p in pats): found.add(t)
    return found

def ancrer(step_text, paragraph_text, units, marks):
    """units : [{'unit','start','end'}] ; marks : [(clé, début, fin)].
    Renvoie {'statut', 'span': (a, b) | None, 'units': [n], 'marks': [clé], 'types': {id}}.
    statut « ancrée » : un empan continu ; « ancrée (mots isolés) » : plusieurs mots, sans empan unique."""
    res = {"statut": "texte libre", "span": None, "units": [], "marks": [], "types": types_evoques(step_text)}
    m = LEAD.match(step_text)
    if not m:
        res["statut"] = "pas d'extrait cité en tête"; return res
    quote = m.group(1)
    a, b, why = locate_quote(quote, paragraph_text)
    if a is not None:
        res["statut"] = "ancrée"; res["span"] = (a, b)
        res["units"] = [u["unit"] for u in units if u["start"] < b and u["end"] > a]
        res["marks"] = [k for k, s, e in marks if a <= s and e <= b]
        return res
    spans, why2 = locate_pieces(quote, paragraph_text)
    if spans:
        res["statut"] = "ancrée (mots isolés)"
        res["units"] = sorted({u["unit"] for u in units for (x, y) in spans if u["start"] < y and u["end"] > x})
        res["marks"] = [k for k, s, e in marks if any(x <= s and e <= y for (x, y) in spans)]
        return res
    res["statut"] = "extrait ambigu (plusieurs occurrences)" if "ambigu" in (why, why2) else why
    return res

if __name__ == "__main__":
    import json, sys, collections
    d = json.load(open(sys.argv[1], encoding="utf-8")); items = d["items"] if isinstance(d, dict) else d
    c = collections.Counter(); n_m = n_t = 0; tot = 0
    for it in items:
        j = it["annotation"].get("justification") or {}
        r = j.get("reasoning")
        if not r: continue
        text = it["paragraph_text"]
        for line in [l.strip() for l in r.split("\n") if l.strip()]:
            tot += 1
            res = ancrer(line, text, it["units"], [(i, mk["start"], mk["start"] + len((mk.get("form") or "").strip())) for i, mk in enumerate(j["marks"]) if mk.get("start") is not None])
            c[res["statut"]] += 1; n_m += bool(res["marks"]); n_t += bool(res["types"])
    print("étapes :", tot)
    for k, v in c.most_common(): print(f"  {v:4d}  {k}")
    print("  avec ≥1 marque citée :", n_m, "| avec ≥1 type évoqué :", n_t)
