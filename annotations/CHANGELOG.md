# Changelog

## 1.1.0 — 2026-12-16
- 250 further examples added (358 in all: Germinal 117, L'Assommoir 120, La Bête humaine 121). Identifiers of the first 108 are unchanged. All 358 files validate and rebuild the knowledge graph byte for byte.

## 1.0.0 — 2026-12-16
- First release of the annotated examples as supplementary material.
- 108 examples (Germinal 33, L'Assommoir 37, La Bête humaine 38) converted from the annotators' working documents; 4 further examples could not be converted and are listed in `not_converted.csv` with the reason.
- Stable identifiers `G-0001`… (Germinal), `A-0001`… (L'Assommoir), `B-0001`… (La Bête humaine), assigned by sorting on the former working number; the former number is kept in `legacy_number`.
- One JSON file per example, validated against `schema/annotation.schema.json` and by `tools/validate_annotations.py`.
- Annotator names and source file names are not included.
- Two marks entered twice by an annotator (G-0029, A-0034) were kept once; the knowledge graph is unchanged (same resource).
