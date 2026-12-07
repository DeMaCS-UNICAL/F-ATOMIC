"""
Run the three judges on every cleaned context and save the approved ones.

Input : the CSV written by clean.py
Output: --output         approved rows only, with the same columns plus original_row_id
        --judgement_log  every verdict of every judge (appended: use a new file for each run)

    poetry run python code/objects/run_judges.py \
        --input experiments/objects/results/cleaned_contexts.csv \
        --output experiments/objects/results/validated_contexts.csv \
        --judgement_log experiments/objects/results/tribunal_judgments.csv \
        --workers 3
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

import pandas as pd
from tqdm.asyncio import tqdm

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.generator import UnifiedGenerator
from core.logger import log
from objects.generation_prompt import RELATION_FIELDS
from objects.multi_judge import MultiJudgeSystem


async def evaluate_row(index: int, row: dict, judge_system: MultiJudgeSystem, sem: asyncio.Semaphore):
    """Return the row index if the context is approved, otherwise None."""
    async with sem:
        try:
            data = dict(row, **{field: json.loads(row[field]) for field in RELATION_FIELDS})
            approved, _ = await judge_system.evaluate_context(row["entity"], data, original_row_id=index)
            return index if approved else None
        except Exception as exc:
            log.error("Evaluation error on row %d ('%s'): %s", index, row.get("entity"), exc)
            return None


async def run(input_csv: str, output_csv: str, judgement_log: str, workers: int):
    if workers <= 0:
        raise ValueError("--workers must be positive.")
    # keep_default_na=False: entities such as "null" or "nan" must stay strings.
    df = pd.read_csv(input_csv, keep_default_na=False)

    async with UnifiedGenerator() as generator:
        judge_system = MultiJudgeSystem(generator, judgement_file=judgement_log)
        sem = asyncio.Semaphore(workers)
        results = await tqdm.gather(
            *(evaluate_row(index, row, judge_system, sem)
              for index, row in enumerate(df.to_dict("records"))),
            desc="Judging contexts",
        )

    approved = [index for index in results if index is not None]
    output = df.iloc[approved].copy()
    output.insert(0, "original_row_id", approved)
    Path(output_csv).parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(output_csv, index=False)
    print(f"Approved {len(approved)} of {len(df)} contexts -> {output_csv}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True, help="CSV written by clean.py")
    ap.add_argument("--output", required=True, help="CSV of the approved contexts")
    ap.add_argument("--judgement_log", required=True, help="CSV with every judge verdict")
    ap.add_argument("--workers", type=int, default=1, help="rows evaluated concurrently (default: 1)")
    args = ap.parse_args()
    asyncio.run(run(args.input, args.output, args.judgement_log, args.workers))


if __name__ == "__main__":
    main()
