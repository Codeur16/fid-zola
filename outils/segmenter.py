"""Découpage d'un paragraphe en propositions (unités). Fonction pure, versionnée.
Règle (celle de l'ontologie, fid:Unit) : on coupe après . ! ? … ; ou : quand ce signe est suivi d'un blanc ou de la fin,
SAUF après une abréviation de la liste ci-dessous ou une initiale (« M. », « Mme », « L. »).
Garanties testées (tests/test_segmenteur.py) : les unités ne se chevauchent pas, aucune n'est vide ou bordée de blancs,
et chacune est la tranche exacte du texte entre ses décalages."""
import re
VERSION = "seg-v2"
ABBREV = {"m", "mm", "mme", "mmes", "mlle", "mlles", "mgr", "dr", "st", "ste", "cie", "mr", "me", "mº", "n°", "p", "pp", "cf", "env", "vol", "chap"}
_CUT = re.compile(r"[.!?…;:]")

def segmenter(text):
    """Renvoie [{'unit','start','end','text'}] ; les décalages sont dans `text` tel quel (aucune normalisation)."""
    n = len(text); cuts = []
    for m in _CUT.finditer(text):
        i = m.end()                                   # position juste après le signe
        if i < n and not text[i].isspace(): continue  # le signe doit être suivi d'un blanc ou de la fin
        if m.group() == ".":
            w = re.search(r"([A-Za-zÀ-ÿ°º]+)$", text[:m.start()])
            if w and (w.group(1).lower() in ABBREV or (len(w.group(1)) == 1 and w.group(1).isupper())): continue
        cuts.append(i)
    bounds, prev = [], 0
    for c in cuts + ([n] if not cuts or cuts[-1] != n else []):
        bounds.append((prev, c)); prev = c
    units = []
    for a, b in bounds:
        seg = text[a:b]; lead = len(seg) - len(seg.lstrip()); tail = len(seg.rstrip())
        if not seg.strip(): continue
        units.append({"unit": len(units), "start": a + lead, "end": a + tail, "text": text[a + lead:a + tail]})
    return units
