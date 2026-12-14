# Objects Experiments

[`results/`](results/README.md) contains the entity extraction and physical-classification outputs, the generated and cleaned forensic contexts, and the tribunal results.

- **Input:** The 9,100-row human-filtered dataset in [`experiments/events/results/`](../events/results/README.md).
- **Extraction:** [`extract_objects.ipynb`](../../analysis/objects/extract_objects.ipynb).
- **Context pipeline** uses the [generation, cleaning, and judging commands](../../code/objects/README.md).
- **Tribunal analysis** is in [`analyze_tribunal_judgments.ipynb`](../../analysis/objects/analyze_tribunal_judgments.ipynb).
- **Reference data:** The separate ConceptNet resource remains under [`data/objects/`](../../data/objects/README.md).
