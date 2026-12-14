# Objects Results

These artifacts are derived from [`forensic_atomic_final.csv`](../../events/results/forensic_atomic_final.csv).

| File | Contents |
|:---|:---|
| `event_entities.csv` | 1,066 distinct entities with mention counts, example events, and governing verbs. |
| `event_entity_mentions.csv` | 3,318 extracted mentions with event and parsing information. |
| `entity_classification.csv` | The 1,066 entities enriched with WordNet-based physical labels and supporting statistics. |
| `extraction_funnel.json` | Counters for 9,100 input rows, 4,648 unique input events, 3,318 kept mentions, and 1,066 entities. |

The classification labels are `yes`, `maybe`, and `no`. The generation command selects `yes`/`maybe` entities and excludes its prompt example entity.

## Context Generation and Evaluation

The supplied run used DeepSeek V3.2 through Eden AI to process 670 entities. It yielded 997 raw contexts, of which 996 remained after cleaning. The tribunal approved 977 of the 996 evaluated contexts (98.09%).

| File | Contents |
|:---|:---|
| [`forensic_atomic_objects_generated_raw.jsonl`](forensic_atomic_objects_generated_raw.jsonl) | Generation responses, parsed contexts, and checkpoint metadata. |
| [`forensic_atomic_objects_generated_raw.csv`](forensic_atomic_objects_generated_raw.csv) | Raw export with one row per generated context. |
| [`forensic_atomic_objects_generated_clean.csv`](forensic_atomic_objects_generated_clean.csv) | Cleaned contexts passed to the judges. |
| [`forensic_atomic_objects_generated_clean_report.json`](forensic_atomic_objects_generated_clean_report.json) | Cleaning counts, removed entries, and relabelled categories. |
| [`forensic_atomic_objects_tribunal_judgments.csv`](forensic_atomic_objects_tribunal_judgments.csv) | Final verdict for each evaluated context and the votes, scores, and reasons from each judge. |
| [`forensic_atomic_objects_tribunal_validated.csv`](forensic_atomic_objects_tribunal_validated.csv) | Approved contexts with their row IDs from the cleaned input. |
| [`forensic_atomic_objects_tribunal_summary.csv`](forensic_atomic_objects_tribunal_summary.csv) | Aggregate approval, score, and agreement statistics exported by the analysis notebook. |

See the [Objects workflow](../../../code/objects/README.md) for generation, cleaning, and judging commands and the [Objects analysis notebooks](../../../analysis/objects/README.md) for extraction and tribunal analysis.
