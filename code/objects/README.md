# Objects Workflow

This folder generates, cleans, and judges forensic contexts for physical entities extracted from the Events dataset. Entity extraction itself is in [`analysis/objects/`](../../analysis/objects/README.md).

```
generate_contexts.py → clean.py → run_judges.py
```

Both generation and judging call models through Eden AI.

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
- **Resume:** Skips entities whose last JSONL record is `ok`; unsuccessful entities can be retried on a later run.
- **Metadata:** Records raw response, parsed contexts, problems, token usage, model identifiers, timestamp, and latency.
- **Parameters:** Temperature 0.7, no seed, maximum 2048 tokens, concurrency 5, and application retry setting `MAX_ATTEMPTS=5`.

The command reads `EDENAI_API_KEY` and `EDENAI_BASE_URL` (default `https://api.edenai.run/v3`) from the environment or root `.env`. It uses its own client and retry logic, not the shared LLM facade.

### Usage

List models and select an ID in the `provider/model` format:

```bash
poetry run python code/objects/generate_contexts.py --list-models deepseek
```

Generate contexts for a pilot batch from the supplied classification table:

```bash
poetry run python code/objects/generate_contexts.py \
  --input experiments/objects/results/entity_classification.csv \
  --out experiments/objects/results/generated_contexts \
  --model YOUR_PROVIDER/YOUR_MODEL --limit 20
```

Relative `--input` and `--out` paths resolve against the working directory. The example writes `generated_contexts.jsonl` and `generated_contexts.csv`. Those generated outputs are not supplied; the current artifacts describe extraction and classification.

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

- **Output:** `--output` holds the approved rows; `--judgement_log` holds every vote, score, and reason.
- **No resume:** Each run judges all rows again. Use a new judgment log for each run.

### Judge configuration

Set `EDENAI_API_KEY` and all six panel variables in the root `.env`, using Eden AI model IDs:

```
EDENAI_BASE_URL=https://api.edenai.run/v3
JUDGE_1_PROVIDER=edenai
JUDGE_1_MODEL=provider/model
JUDGE_2_PROVIDER=edenai
JUDGE_2_MODEL=provider/model
JUDGE_3_PROVIDER=edenai
JUDGE_3_MODEL=provider/model
USE_SINGLE_JUDGE_PROVIDER=false
```

Without the panel variables, the judges default to the direct OpenAI, Anthropic, and Gemini APIs. These variables are shared with the Events judges. `JUDGE_SEMAPHORE` limits concurrent calls per provider, so with this panel it is the limit for all three judges together. Calls use temperature 0.7 and at most 2048 tokens.

```bash
poetry run python code/objects/run_judges.py \
  --input experiments/objects/results/cleaned_contexts.csv \
  --output experiments/objects/results/validated_contexts.csv \
  --judgement_log experiments/objects/results/tribunal_judgments.csv \
  --workers 3
```
