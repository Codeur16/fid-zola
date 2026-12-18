# FID-Zola annotation guide

Version 1.0.0 (2026-12-16). This guide describes the categories used in the annotated examples and the 15 guide rules that were derived from the annotators' own rules. It is a **description of what the annotations contain**; the annotation and adjudication procedure itself is in `README.md` (section *Annotation protocol*), where the authors complete what is not recorded in the files.

## 1. Task

For each paragraph taken from *Germinal*, *L'Assommoir* or *La Bête humaine* (Zola), decide whether it contains **free indirect discourse** (French *discours indirect libre*, DIL; FID in the paper): the narrator's text carries a character's words or thoughts without quotation marks, dashes or a subordinating speech verb, usually in the third person and the tenses of narration. Give the exact passage, who speaks, which linguistic marks support the decision, the rules applied, and a step-by-step justification.

## 2. Verdicts

| Value | Meaning |
|---|---|
| `DIL` | free indirect discourse, certain |
| `DIL_AMBIGUOUS` | free indirect discourse probable but ambiguous (the narrator's voice cannot be excluded) |
| `NO_FID` | none; `non_fid_type` says what the paragraph is instead |

`non_fid_type` for `NO_FID`: `NARRATION` (narrator only), `DIRECT` (quoted speech), `INDIRECT` (subordinated speech or thought), `MIXED` (several of these, no single type for the paragraph).

## 3. Unit labels

A paragraph is cut into units (clauses or sentences, cut by the project's automatic segmenter, tag in `segmenter.json`). **The expert gives the first and last words of the FID passage (`delimitation`); the unit labels are derived from that delimitation and the verdict, they are not labelled one by one by hand.** Units outside the delimited passage have `label: null` unless the whole paragraph is `NARRATION`, `DIRECT` or `INDIRECT`.

| Label | Meaning |
|---|---|
| `NARRATION` | On n'entend que le narrateur. |
| `DIRECT` | Paroles citées avec tiret, guillemets ou incise, à la personne et au temps du personnage. |
| `INDIRECT` | Paroles ou pensées dans une subordonnée dépendant d'un verbe de parole ou de pensée (que, si, ce que…). |
| `DIL` | Voix du personnage sans marque de citation ni subordination, à la 3e personne et aux temps du récit, avec au moins une marque de sa voix. |
| `DIL_AMBIGUOUS` | Introducteur et transposition présents mais AUCUNE marque de la voix du personnage (R7). Compte comme DIL pour T1, avec un degré de certitude moindre. |

## 4. Mark types

A *mark* is a form in the text that supports (`pour`), argues against (`contre`) or merely frames (`cadre`) a free-indirect reading. Marks are cited by the annotator as words; **their character offsets were found automatically** by locating the cited form in the unit. A cited form that could not be located is not stored as a mark (see `conversion_notes`); the type may still appear in `mark_types_shown`.

Polarity: `pour` = plaide pour le DIL; `contre` = plaide contre (direct, indirect, narration); `cadre` = cadre : introducteur ou transposition, ne tranche pas seul.

| Id | Polarity | Definition | Example (French) |
|---|---|---|---|
| `SpeechOrThoughtVerb` | cadre | Verb announcing speech or thought, NOT followed by que/si (a strong introducer). | elle se disait ; il songeait |
| `AttitudeVerb` | cadre | Gesture or reaction pointing to the character's consciousness (a weak introducer). | elle éclata en sanglots |
| `Colon` | cadre | Colon announcing what the character thinks or says, without quotation marks or dash (a strong introducer). | Il pensait : … (sans guillemets) |
| `ThirdPerson` | cadre | Third-person pronoun or name designating the character whose voice is heard. | il, elle, Lantier |
| `Imperfect` | cadre | Imperfect as backshift (in direct speech: present tense). | il découchait |
| `Pluperfect` | cadre | Pluperfect as backshift (in direct speech: passé composé). | il n'était pas rentré |
| `Conditional` | cadre | Conditional as backshift (in direct speech: future tense). | ça ne durerait pas |
| `Question` | pour | Question not introduced by a speech verb (an inverted tag such as « se demanda-t-il » is an inquit clause, not a subordinating introducer). | Que faisait-il là ? |
| `Exclamation` | pour | Exclamative sentence or exclamation mark expressing the character's emotion. | C'était comique ! |
| `WordSentence` | pour | Oral-register sentence-word at the beginning of a unit. | Non, Oui, Vrai, Dame, Allons |
| `Interjection` | pour | Interjection or oath. | Ah, Oh, mon Dieu |
| `Connector` | pour | Connector that articulates the character's thinking rather than the narration. | puis, enfin, seulement, d'ailleurs, pourtant |
| `FamiliarLexicon` | pour | Word or turn of phrase from the character's register, which the narrator would not use. | crever, flanquer, la banban |
| `PronounOn` | pour | « on » speaking on behalf of the character or of their group. | on a beau être modeste |
| `Deictic` | pour | Word locating the scene from the character's standpoint, in a past-tense narrative. | là, ici, maintenant, demain |
| `QuoteOrDash` | contre | Quotation marks or dash opening a turn of speech: direct discourse. | – Tu vas venir te coucher. |
| `Incise` | contre | Narrator's clause inserted to attribute speech (dit-elle, continua-t-il), with its complements. Marks inside it belong to the narrator. | dit-elle d'un air d'ennui, comme si… |
| `SubordinatingSpeechVerb` | contre | Speech or thought verb followed by a subordinate clause (que, si, ce que, pourquoi): indirect discourse. | on criait que ça ne durerait pas |
| `FirstSecondPerson` | contre | je, tu, nous, vous uttered by the character: untransposed speech, i.e. direct discourse. | Tu vas venir te coucher. |
| `SimplePast` | contre | Passé simple of narration describing an action seen from outside: the narrator speaks. | il s'approcha ; il tenta de se lever |

## 5. Guide rules G01–G16

Fixed rules derived from the annotators' own rules; they were not learned from data. Rule G10 does not exist (the numbering skips it). Each rule says: if the listed mark types are present and the excluded ones absent, conclude free indirect discourse, with the stated certainty (empty = certain).

| Rule | Family | Requires | Excludes | Certainty | Meaning (French statement) |
|---|---|---|---|---|---|
| G01 | cadre | SpeechOrThoughtVerb, Colon, ThirdPerson | QuoteOrDash, SubordinatingSpeechVerb | certain | Si un verbe de parole ou de pensée est suivi de deux-points, puis d'un propos à la 3e personne, sans subordination ni guillemets ni tirets, alors il s'agit du DIL. |
| G02 | cadre | SpeechOrThoughtVerb, ThirdPerson | QuoteOrDash, SubordinatingSpeechVerb | certain | Si un verbe de parole ou une activité langagière résume des propos que développent des phrases non subordonnées à la 3e personne, sans guillemets ni tirets, alors il s'agit du DIL. |
| G03 | cadre | Colon, ThirdPerson | QuoteOrDash, SubordinatingSpeechVerb | certain | Si des deux-points ouvrent un propos à la 3e personne, sans guillemets ni tirets ni subordination, alors il s'agit du DIL. |
| G04 | cadre | AttitudeVerb, ThirdPerson | QuoteOrDash, SubordinatingSpeechVerb | Ambiguous | Si un verbe d'attitude, de refus ou d'état affectif précède un propos à la 3e personne, sans guillemets ni tirets ni subordination, alors le passage peut être du DIL. |
| G05 | sans introducteur | Interjection, ThirdPerson | SpeechOrThoughtVerb, QuoteOrDash | certain | Si une interjection apparaît à la 3e personne, sans verbe de parole ou de pensée, guillemets ni tirets, alors il s'agit probablement du DIL. |
| G06 | sans introducteur | Exclamation, ThirdPerson | SpeechOrThoughtVerb, QuoteOrDash | certain | Si une phrase exclamative apparaît à la 3e personne, sans verbe de parole ou de pensée, guillemets ni tirets, alors il s'agit probablement du DIL. |
| G07 | sans introducteur | Question, ThirdPerson | SpeechOrThoughtVerb, QuoteOrDash | certain | Si une phrase interrogative directe apparaît à la 3e personne, sans verbe de parole ou de pensée, guillemets ni tirets, alors il s'agit probablement du DIL. |
| G08 | sans introducteur | Conditional, ThirdPerson | SpeechOrThoughtVerb, QuoteOrDash | certain | Si un raisonnement au conditionnel apparaît à la 3e personne, sans verbe de parole ou de pensée, guillemets ni tirets, alors il s'agit probablement du DIL. |
| G09 | sans introducteur | Imperfect, ThirdPerson | SpeechOrThoughtVerb, SubordinatingSpeechVerb, QuoteOrDash | certain | Si un passage à la 3e personne à l'imparfait n'a ni verbe introducteur, ni subordination, ni guillemets ni tirets, alors il s'agit probablement du DIL. |
| G11 | sans introducteur | Incise | QuoteOrDash | Ambiguous | Si un verbe de parole en incise encadre un propos sans guillemets ni tirets, alors le propos peut être du DIL et l'incise l'introduit. |
| G12 | voix du personnage | FamiliarLexicon, ThirdPerson | QuoteOrDash | Ambiguous | Si un passage à la 3e personne et au passé garde un vocabulaire familier ou oral propre au personnage, sans guillemets ni tirets, alors la voix du personnage se superpose à celle du narrateur : DIL possible. |
| G13 | voix du personnage | Connector, ThirdPerson | QuoteOrDash | Ambiguous | Si un connecteur argumentatif articule le raisonnement d'un passage à la 3e personne, sans guillemets ni tirets, alors le passage rend l'argumentation du personnage : DIL possible. |
| G14 | voix du personnage | PronounOn, ThirdPerson | QuoteOrDash | Ambiguous | Si le pronom « on » parle au nom du personnage ou de son groupe dans un passage à la 3e personne, sans guillemets ni tirets, alors la voix du personnage se superpose à celle du narrateur : DIL possible. |
| G15 | voix du personnage | Deictic, ThirdPerson | QuoteOrDash | Ambiguous | Si un déictique ou un démonstratif situe la scène depuis le personnage dans un passage à la 3e personne, sans guillemets ni tirets, alors le point de vue est celui du personnage : DIL possible. |
| G16 | ambiguïté | Imperfect, ThirdPerson | Question, Exclamation, FamiliarLexicon, Interjection, WordSentence, SpeechOrThoughtVerb, QuoteOrDash | Ambiguous | Si un passage à la 3e personne à l'imparfait n'a ni interrogation, ni exclamation, ni marque d'oralité, ni verbe introducteur, ni guillemets ni tirets, alors il est ambigu entre le DIL et le récit. |

The per-example `rules` field holds the annotator's own rules for that example, numbered R1, R2… *locally* (R1 of one example has nothing to do with R1 of another). The mapping from those free-text rules to G01–G16 is in the repository file `regles/correspondance_regles_expertes.csv`.

## 6. What an example file contains

See `schema/annotation.schema.json` (machine-readable) and the field list in `README.md`. Free-text fields (`reasoning`, `rules`, `effects`, `expert_answer`) are kept in French, as written by the annotators; they are not translated.

## 7. Known limits of the annotations

- One verdict per paragraph; no per-unit gold labelling by hand.
- 12 examples have no written reasoning and 9 have no written answer (certainty defaults to `DIL`); see `conversion_notes`.
- Three examples (G-0003, G-0029, B-0010) assert that a mark type is absent and also cite it; flagged in `conversion_notes`; the values are kept as annotated.
- Page numbers are those written by the annotators and depend on the edition they used; they are not normalised.
