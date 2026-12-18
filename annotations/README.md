# FID-Zola annotated examples (supplementary material)

Expert annotations of free indirect discourse (FID, French *discours indirect libre*) in paragraphs from three novels by Émile Zola: *Germinal*, *L'Assommoir*, *La Bête humaine*. They are the only source from which the FID-Zola knowledge graph is populated.

Version 1.0.0, 2026-12-16. Companion of the FID-Zola ontology and knowledge graph (resource paper, ESWC 2027).

## Contents

| Path | What it is |
|---|---|
| `examples/<work>/<ID>.json` | one annotated paragraph per file (358 files) |
| `index.csv` | one line per example: id, former number, work, page, verdict, speaker, number of units / FID units / marks |
| `not_converted.csv` | 4 working examples that could not be converted, with the reason |
| `schema/annotation.schema.json` | JSON Schema (draft 2020-12) of an example file |
| `vocabulary/mark_types.json`, `vocabulary/unit_labels.json` | the 16 mark types in use and the unit labels, with definitions |
| `ANNOTATION_GUIDE.md` | definitions, verdicts, mark types, guide rules G01–G16, known limits |
| `segmenter.json` | tag of the segmenter that cut paragraphs into units |
| `tools/validate_annotations.py` | schema + consistency checks (exit code 0 = valid) |
| `tools/examples_to_population_input.py` | merges the example files into the one input file of the KG population script |
| `README.fr.md` | French translation of this file |
| `CHANGELOG.md` | history |

## Numbers

| | Germinal | L'Assommoir | La Bête humaine | Total |
|---|---|---|---|---|
| Examples | 117 | 120 | 121 | 358 |
| FID, certain (`DIL`) | 58 | 44 | 52 | 154 |
| FID, ambiguous (`DIL_AMBIGUOUS`) | 8 | 6 | 7 | 21 |
| No FID (`NO_FID`) | 51 | 70 | 62 | 183 |

`NO_FID` examples: `DIRECT` 86, `NARRATION` 65, `MIXED` 26, `INDIRECT` 6. In total: 1,687 units (432 labelled as FID), 456 localised marks, 1,804 reasoning steps, 121 examples with a named speaker. The examples reached us in two batches (108, then 250); their annotation conventions differ (see the paper).

## An example file

Fields: `id`, `legacy_number`, `work`, `page`, `paragraph_id`, `text`, `verdict`, `non_fid_type`, `delimitation` (first and last words of the FID passage), `units` (character offsets and label), `speaker`, `introducer_unit`, `marks` (type, form, character offset), `mark_types_shown`, `types_asserted_without_form`, `types_asserted_absent`, `point_of_view_cues`, `effects`, `rules`, `reasoning`, `expert_answer`, `conversion_notes`. Meaning and constraints are in `schema/annotation.schema.json`. `paragraph_id` is the work name, `X`, and the first 8 hex digits of the SHA-256 of `text`: it is the identifier of the paragraph in the knowledge graph.

Free-text fields are in French, as written by the annotators.

## How the files were produced

1. Annotators wrote each example in a structured word-processing template: text, first and last words of the FID passage, cues, effects, rules, reasoning, answer.
2. A script (`tools` of the project repository, not included here) converted the documents. It cut each paragraph into units, **derived the unit labels from the delimitation and the answer**, and **located each cited mark in the text by string search**. Anything it could not place is reported in `conversion_notes` (21 examples have at least one note) or in `not_converted.csv`.
3. The converted data was split into one file per example with stable identifiers (this release).

The converted data reproduces the knowledge graph exactly: merging these files, applying the character table of the project (`liens/personnages.csv`, which unifies speaker spellings and leaves the speaker of G-0027 unset) and populating the graph gives a byte-identical N-Triples file (SHA-256 `729364a5c5def226…`, 35,706 data triples) to the one published with the resource. The commands are listed under Validation.

## Annotation protocol

The examples were annotated by domain experts in the structured template described above. The files contain one final annotation per example. Annotator identities, individual annotators' versions and any adjudication trace are deliberately not part of this release, and no inter-annotator agreement figure is published with it. The paragraphs arrived in two batches (108 and 250 paragraphs) whose conventions differ: the share of paragraphs with FID is 81 % in the first and 58 % in the second.

## Known issues

- **Speaker of G-0027** (former example 098, *Germinal*): the annotator wrote *Coupeau*, a character of *L'Assommoir*. The value is kept as written, and the knowledge graph creates no character for it.
- **Page numbers** are as written by the annotators and depend on the edition used (values up to 883 occur). A-0001 gives page 872 for *L'Assommoir*, a value that may be a typing error; it is kept as written.
- **Missing parts**: 12 examples have no written reasoning, 9 have no written answer (certainty then defaults to `DIL`). G-0003, G-0029 and B-0010 assert that a mark type is absent and also cite it.
- **Not converted**: former examples 015, 031, 033, 053 (reasons in `not_converted.csv`). Former numbers 8, 20 and 28 were never present in the working documents; two examples had no readable number (`legacy_number` is `null`).
- Marks that an annotator cited but that could not be found in the text are not stored (9 forms), and 3 more lie outside the delimited passage.

## Validation

```
python3 tools/validate_annotations.py        # expected: 358 files checked, 0 problem(s)
python3 tools/examples_to_population_input.py . population_input.json
```

To rebuild the graph, run these three commands from the root of the project record (the folder that holds `populate.py`):

```
python3 annotations/tools/examples_to_population_input.py annotations population_input.json
python3 outils/appliquer_personnages.py population_input.json population_input_personnages.json
python3 populate.py population_input_personnages.json -o out/        # out/fid_kg.nt has SHA-256 729364a5c5def226…
```

The checks: JSON Schema; identifier and file name agree; `paragraph_id` matches the text; units are consecutive, contiguous slices of the text; verdict, `non_fid_type`, labels and delimitation agree; every mark is the exact text at its offset, inside its unit, with a known type; no duplicates.

## Licence and citation

The annotations are released under the [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) licence. The text of the novels is in the public domain; the annotations are the work of the annotators and the authors. To cite them, use the DOI of the Zenodo record that holds this material and the authors listed there (Njiosseu, Njoya, Chudasama, Purohit, Vidal).

## Contact

Charles Loic Njiosseu, TIB – Leibniz Information Centre for Science and Technology, Hannover, Germany.
