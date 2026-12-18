# Fine-tuning baselines (test set, 72 paragraphs, 31 with FID)

Results reported in Section 6 of the paper, three seeds per tuned variant (`nocot`, `cot`, `cot_kg`), plus the constant answers and the untuned model.

| File | Content |
|---|---|
| `tableau_principal.csv` | Mean, standard deviation, min, max and per-seed 95 % bootstrap intervals, by system and metric. |
| `par_execution.csv` | All metrics for each run (system × seed), with the epoch chosen on dev. |
| `par_oeuvre.csv` | Same metrics per novel (22, 25 and 25 paragraphs: too few to interpret). |
| `raisonnement.csv` | Quality of the generated explanations (TF-IDF cosine, ROUGE, rule precision/recall, unfounded quotations). |
| `comparaisons_appariees.csv` | Paired bootstrap differences and exact McNemar tests between systems, per seed. |

Metric definitions: `outils/` and the fine-tuning project's `metrics.py` (exact match on the four fields, detection F1, unit F1, units exact on paragraphs with FID, certainty, correct rejections; an unreadable answer counts as wrong).
