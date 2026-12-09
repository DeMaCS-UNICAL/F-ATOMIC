import asyncio
import csv
import json
from pathlib import Path

from config.settings import settings
from core.generator import UnifiedGenerator
from core.llm_providers import InvalidLLMResponse
from core.logger import log
from objects.generation_prompt import RELATION_FIELDS
from objects.judges_prompt import build_messages, parse_judgment


class MultiJudgeSystem:
    """Approve unchanged annotations with at least two approvals and mean score >= 60."""

    def __init__(self, generator: UnifiedGenerator, judgement_file: str):
        self.gen = generator
        self._judge_panel = settings.judge_panel()
        if settings.JUDGE_SEMAPHORE_LIMIT <= 0:
            raise ValueError("JUDGE_SEMAPHORE must be positive.")
        # Fail locally before writing a log or starting any entity/API calls.
        for provider, model in self._judge_panel:
            self.gen.validate_configuration(provider, model)
        self.semaphores = {
            provider: asyncio.Semaphore(settings.JUDGE_SEMAPHORE_LIMIT)
            for provider, _ in self._judge_panel
        }
        self.judgement_file = Path(judgement_file)
        self.columns = [
            "original_row_id", "entity", "status", "score_avg_all",
            "score_avg_approvers", "approvals_count", "majority_vote",
        ] + [
            f"judge{slot}_{field}"
            for slot in range(1, 4)
            for field in ("provider", "model", "vote", "score", "reason")
        ]
        if self.judgement_file.exists():
            with self.judgement_file.open(newline="", encoding="utf-8-sig") as source:
                header = next(csv.reader(source), None)
            if header != self.columns:
                raise ValueError(
                    f"Incompatible judgment log header: {self.judgement_file}. "
                    "Select a new log file; existing files are not modified."
                )
        else:
            self.judgement_file.parent.mkdir(parents=True, exist_ok=True)
            with self.judgement_file.open("x", newline="", encoding="utf-8") as destination:
                csv.writer(destination).writerow(self.columns)

    async def _call_judge(self, provider: str, model: str, entity: str, data: dict) -> dict:
        detail = {"provider": provider, "model": model}
        async with self.semaphores[provider]:
            compact = {
                field: data.get(field, [] if field in RELATION_FIELDS else "")
                for field in ["crime_category", "crime_subcategory", "brief_context", *RELATION_FIELDS]
            }
            system, user = (m["content"] for m in build_messages(entity.replace("_", " "), json.dumps(compact)))
            try:
                response = await self.gen.generate(provider, model, user, system_prompt=system, temperature=0.2)
            except InvalidLLMResponse as exc:
                log.warning("Judge %s/%s returned an invalid API response (no retry): %s", provider, model, exc)
                return dict(detail, vote="error", score=0, reason=f"response_error: {exc}")
            except Exception as exc:
                # The generator has already exhausted retries or identified a permanent failure.
                log.warning("Judge %s/%s API call failed; counting score=0: %s", provider, model, exc)
                return dict(detail, vote="error", score=0, reason=f"api_error: {exc}")
            try:
                result = parse_judgment(response, source=f"{provider}/{model} | {entity}")
                return dict(detail, **result.model_dump())
            except ValueError as exc:  # includes pydantic.ValidationError
                log.warning("Judge %s/%s verdict validation failed (no retry): %s", provider, model, exc)
                return dict(detail, vote="error", score=0, reason=f"validation_error: {exc}")

    async def evaluate_context(self, entity: str, data: dict, original_row_id: int = -1):
        """Return (True, original data) or (False, None) after exactly one voting round."""
        results = await asyncio.gather(*(
            self._call_judge(provider, model, entity, data)
            for provider, model in self._judge_panel
        ))
        approvals = sum(result["vote"] == "approve" for result in results)
        average = sum(result["score"] for result in results) / 3
        approved = approvals >= 2 and average >= 60
        self._log_verdict(original_row_id, entity, "APPROVED" if approved else "REJECTED", results)
        return (True, data) if approved else (False, None)

    def _log_verdict(self, original_row_id: int, entity: str, status: str, details: list[dict]):
        approvals = [result for result in details if result["vote"] == "approve"]
        row = [
            original_row_id, entity, status,
            round(sum(result["score"] for result in details) / 3, 2),
            round(sum(result["score"] for result in approvals) / len(approvals), 2) if approvals else 0,
            len(approvals), len(approvals) >= 2,
        ]
        for detail in details:
            row.extend(detail[field] for field in ("provider", "model", "vote", "score", "reason"))
        with self.judgement_file.open("a", newline="", encoding="utf-8") as destination:
            csv.writer(destination).writerow(row)
