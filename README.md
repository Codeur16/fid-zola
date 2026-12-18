# FID-Zola v1.1.0: a knowledge graph of free indirect discourse in Zola

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25328296.svg)](https://doi.org/10.5281/zenodo.25328296) · CC BY 4.0 · archived release: https://doi.org/10.5281/zenodo.25328296

An OWL ontology, a knowledge graph and supporting material for **free indirect discourse** (FID, in French *discours indirect libre*, DIL) in three novels by Émile Zola: *Germinal*, *L'Assommoir* and *La Bête humaine*. The graph is populated only from expert annotations.

> Résumé en français à la fin du fichier.

## What is in this record
| Item | Content |
|---|---|
| `fid_kg.nt` (also `kg/fid_kg.nt`) | The knowledge graph, N-Triples, 46,092 lines (ontology, rules and data). SHA-256 begins `729364a5c5def226`; full sums in `SHA256SUMS.txt`. |
| `ontologie/fid_ontology.ttl`, `ontologie/fid_shapes.ttl` | OWL ontology (namespace `https://w3id.org/fid-zola/ontology#`) and SHACL shapes. |
| `kg/` | Turtle data, `ancrage_etapes.csv` (links of reasoning steps to text), `erreurs.csv`, SHACL report. |
| `annotations/` | Annotation guide, JSON schema, vocabularies and the 358 annotated paragraphs as one file each, with an index. |
| `donnees_fusion_358/` | Merged annotation file used to populate the graph (`annotations_pour_peuplement.json`), the experts' written reasoning and rules (`annotations_expertes_extras.json`, without file or author information), and the conversion log. |
| `regles/` | 15 guide rules, 26 rules mined with AMIE 3, and a bank of 912 exhaustively enumerated conjunctive rules, with their support, confidence and head coverage. |
| `dataset/` | Fine-tuning data: `nocot/` and `cot/` (plus `cot_kg/`, an ablation); 250 train, 36 dev and 72 test paragraphs. See `dataset/LISEZ-MOI.md`. |
| `resultats_finetuning/` | Results of the fine-tuning baselines of the paper (CSV, three seeds): see its `LISEZ-MOI.md`. |
| `outils/`, `populate.py`, `tests/`, `Makefile`, `requetes/` | Population, validation, rule mining, dataset construction and test code; SPARQL competency questions. |

## Content in numbers
- 358 paragraphs: *Germinal* 117, *L'Assommoir* 120, *La Bête humaine* 121. 175 contain FID (154 certain, 21 ambiguous) and 183 do not.
- 1,687 units (432 FID), 267 passages, 456 localized marks, 37 characters, 346 reasonings with 1,804 steps.
- 35,706 data triples, rules excluded. Five `owl:sameAs` links to Wikidata: three works and two characters. The other characters are not linked.
- Rules in the graph: 15 guide, 26 AMIE 3, 912 from the exhaustive bank.

## Checks (reproducible from this record)
SHACL conformance, HermiT consistency, 52 injected errors all rejected, 13 SPARQL competency questions, link of every located reasoning step to the text with no gap (1,344 spans), and a deterministic rebuild: `python3 populate.py donnees_fusion_358/annotations_pour_peuplement.json -o out/` gives a graph with the same SHA-256 as `fid_kg.nt`.

## Rebuilding
Python 3 (tested with 3.13), packages in `requirements.txt`. `make kg` rebuilds the graph; `make controles` runs the checks (HermiT needs Java). Rebuilding the fine-tuning data re-mines rules with AMIE 3, which needs Java and the AMIE jar (`amie-dev.jar`, CC BY 4.0, not redistributed here; place it at `outils/amie/amie-dev.jar`).

## What is not included, and limits
- **The experts' original Word files are not redistributed.** Annotator names, source file names and per-annotation provenance are deliberately absent from the graph and from these files.
- **No fine-tuning result is part of this record.** `dataset/` holds training data only; no model has been trained on it by the authors.
- The annotations arrived in two batches (108 and 250 paragraphs) whose conventions differ: the share of FID is 81 % in the first and 58 % in the second. Models can learn the batch rather than FID.
- The chains of reasoning in `dataset/cot/` are assembled by code from the graph and the experts' own wording; they are neither hand-written nor produced by a language model.
- Rules mined with AMIE and in the bank are learned on these paragraphs; their precision is not an estimate of generalisation.
- Persistent URIs under `w3id.org/fid-zola/` resolve only once the w3id registration is done.

## Licence and citation
Copyright © 2026 Charles Loic Njiosseu, Laura Njoya, Yashrajsinh Chudasama, Disha Purohit and Maria-Esther Vidal.

All files of this record (ontology, SHACL shapes, knowledge graph, annotations, rules, fine-tuning data and code) are released under the [Creative Commons Attribution 4.0 International licence (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/), the licence declared in the ontology file. The text of the novels is in the public domain. The AMIE 3 jar, which is not part of this record, has its own CC BY 4.0 licence.

**How to cite.** Use the DOI that always points to the latest version, https://doi.org/10.5281/zenodo.25328296 (each version also has its own DOI, shown on its page):

> Njiosseu, C. L., Njoya, L., Chudasama, Y., Purohit, D., & Vidal, M.-E. (2026). *FID-Zola: a knowledge graph of free indirect discourse in Zola* (version 1.1.0) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.25328296

The resource is described in a paper for the ESWC 2027 Resources Track.

**Contact.** Charles Loic Njiosseu, TIB – Leibniz Information Centre for Science and Technology, Hannover, Germany.

---
## Résumé en français
Ontologie OWL, graphe de connaissances et matériel associé sur le **discours indirect libre** dans *Germinal*, *L'Assommoir* et *La Bête humaine* de Zola. Le graphe est peuplé uniquement à partir d'annotations expertes (358 paragraphes, 175 avec DIL). Il comprend 35 706 triplets de données et trois familles de règles (15 du guide, 26 AMIE 3, 912 d'une banque exhaustive). Les fichiers Word d'origine, les noms des annotateurs et la provenance par annotation ne sont pas publiés. `dataset/` contient les données de fine-tuning, sans aucun résultat d'entraînement. Le jar AMIE 3 n'est pas redistribué. Copyright © 2026 des cinq auteurs ; licence : CC BY 4.0 pour l'ensemble des fichiers ; la citation est donnée dans la section « Licence and citation ».
