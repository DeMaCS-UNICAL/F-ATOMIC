# Objects Workflow

This folder generates, cleans, and judges forensic contexts for physical entities extracted from the Events dataset. Entity extraction itself is in [`analysis/objects/`](../../analysis/objects/README.md).

```
generate_contexts.py → clean.py → run_judges.py
```

Generation calls models through Eden AI. Judging uses the shared provider configuration. The panel example below routes all three judges through Eden AI.

## `generation_prompt.py`

Defines the forensic taxonomy, entity prompt, response schema, and content checks.

- **Input:** An entity.
- **Generation:** Requests up to two forensic contexts.
- **Relations:** `IsA`, `UsedFor`, `AtLocation`, `MadeOf`, `PartOf`, `HasProperty`, and `HasA`.
- **Validation:** Parses contexts into Pydantic objects and reports content problems separately.
- **Example handling:** Excludes the prompt's example entity from generation.

## `generate_contexts.py`

Queries Eden AI for the selected entities using its existing standalone OpenAI-compatible client.

- **Input:** A CSV containing `entity` and `physical` columns. Rows labelled `yes` or `maybe` are eligible.
- **Output:** A JSONL call log/checkpoint and a CSV with one row per entity/context.
- **Resume** uses the last JSONL record for each entity. Records marked `ok` are skipped even after a prompt or model change. Use a new `--out` prefix to regenerate with a new prompt or model.
- **Metadata** includes the raw response, parsed contexts, problems, token usage, model identifiers, prompt version, timestamp, and latency.
- **Parameters:** Temperature 0.7, no seed, maximum 2048 tokens, concurrency 5, and application retry setting `MAX_ATTEMPTS=5`.

The command reads `EDENAI_API_KEY` and `EDENAI_BASE_URL` (default `https://api.edenai.run/v3`) from the environment or root `.env`. It uses its own client and retry logic, not the shared LLM facade.

### Usage

List models and select an ID reported by Eden AI.

```bash
poetry run python code/objects/generate_contexts.py --list-models deepseek
```

The following command generates contexts for a pilot batch from the supplied classification table.

```bash
poetry run python code/objects/generate_contexts.py \
  --input experiments/objects/results/entity_classification.csv \
  --out experiments/objects/results/generated_contexts \
  --model YOUR_PROVIDER/YOUR_MODEL --limit 20
```

Relative `--input` and `--out` paths resolve against the working directory. The example writes `generated_contexts.jsonl` and `generated_contexts.csv`. `--limit 20` caps the number of eligible pending entities. Omit `--limit` to process all pending entities.

## `clean.py`

Cleans the generated contexts before judging.

- **Input:** The JSONL written by `generate_contexts.py`.
- **Items:** Lowercases and trims them; removes duplicates, empty or filler text, non-Latin text, generic terms, and repetitions of the entity name.
- **Labels:** Maps known off-taxonomy subcategories to valid ones (from the Events cleaning notebook) and derives the category from the subcategory.
- **Contexts:** Drops those with an unmapped subcategory, with an unusable `brief_context`, or with no relation items left.
- **Limits:** Items over the length or count limits are kept and listed in `problems`.
- **Output:** `<out>.csv` and `<out>_report.json` with removal and relabelling counts.

```bash
poetry run python code/objects/clean.py \
  --input experiments/objects/results/generated_contexts.jsonl \
  --out experiments/objects/results/cleaned_contexts
```

## `judges_prompt.py`

Defines the judge prompt (`INTEGRITY`, `PLAUSIBILITY`, `DERIVABILITY`, `CONSISTENCY`) and the `Judgment` schema. Scores of 60 or more mean `approve`; a vote that contradicts its score is corrected and logged in `logs/pipeline.log`.

## `multi_judge.py`

Sends one entity/context to three judges in parallel.

- **Decision:** At least two approvals and a mean score of at least 60.
- **Errors:** A failed call or unreadable verdict counts as `vote=error`, `score=0`.

## `run_judges.py`

Judges every row of the cleaned CSV.

- **Output** includes the approved rows in `--output` and each judge's provider, model, vote, score, and reason in `--judgement_log`.
- **Reruns** evaluate all rows again and append to an existing judgment log. Use a new log path for each run.

### Judge configuration

Set `EDENAI_API_KEY` in the root `.env` and use the panel settings below with your Eden AI model IDs.

```dotenv
EDENAI_BASE_URL=https://api.edenai.run/v3
JUDGE_1_PROVIDER=edenai
JUDGE_1_MODEL=provider/model
JUDGE_2_PROVIDER=edenai
JUDGE_2_MODEL=provider/model
JUDGE_3_PROVIDER=edenai
JUDGE_3_MODEL=provider/model
USE_SINGLE_JUDGE_PROVIDER=false
```

The default panel uses the direct OpenAI, Anthropic, and Gemini APIs. Panel settings are shared with the Events judges. `--workers` controls how many contexts are evaluated concurrently. `JUDGE_SEMAPHORE` limits concurrent calls per provider, so the three Eden AI judges share one limit. Calls use temperature 0.2 and at most 2048 tokens.

```bash
poetry run python code/objects/run_judges.py \
  --input experiments/objects/results/cleaned_contexts.csv \
  --output experiments/objects/results/validated_contexts.csv \
  --judgement_log experiments/objects/results/tribunal_judgments.csv \
  --workers 3
```

To analyze this example run, open the [Objects tribunal notebook](../../analysis/objects/analyze_tribunal_judgments.ipynb) and set `JUDGE_LOG` to `experiments/objects/results/tribunal_judgments.csv`.
