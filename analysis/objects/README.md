# Objects Analysis

## `extract_objects.ipynb`

Extracts entity candidates from human-filtered forensic events and classifies their physical senses.

- **Input:** `experiments/events/results/forensic_atomic_final.csv` with 9,100 event annotations.
- **Processing:** Normalizes event placeholders, extracts candidates with spaCy, applies structural filters, and classifies physical senses using WordNet.
- **Tables:** Writes `event_entities.csv`, `event_entity_mentions.csv`, and `entity_classification.csv` under `experiments/objects/results/`.
- **Counters:** Writes `experiments/objects/results/extraction_funnel.json`.
- **Supplied results:** 1,066 distinct entities and 3,318 mentions.


### Requirements

Use the project's Poetry environment as the notebook kernel. `poetry install` provides pandas, **spaCy**, the **`en_core_web_sm`** model (3.8.0, downloaded from the spaCy models GitHub releases), and **NLTK**. The **WordNet** corpus is not a Poetry dependency: the notebook downloads it during initialization, which needs network access the first time.

The supplied `data/objects/en_conceptnet.json` is a separate resource and is not used by this notebook.

After extraction, follow the [Objects workflow](../../code/objects/README.md) to generate, clean, and judge forensic contexts for the eligible entities.

## `analyze_tribunal_judgments.ipynb`

Analyzes context approval rates, score distributions, per-model verdicts, rejection reasons, and judge agreement. It also compares approval policies and computes pairwise Cohen's kappa on valid votes.

- **Input** defaults to `experiments/objects/results/forensic_atomic_objects_tribunal_judgments.csv`. Set `JUDGE_LOG` to analyze another run.
- **Output** defaults to `experiments/objects/results/forensic_atomic_objects_tribunal_summary.csv`. Set `SUMMARY_CSV` to write the summary to a different file.
- **Kernel** uses pandas and scikit-learn from the project's Poetry environment.
