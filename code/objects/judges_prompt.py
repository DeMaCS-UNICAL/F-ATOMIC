"""
    messages = build_messages("crowbar")
    ctxs = parse_output(raw_text)          # list of validated ObjectContext
    problems = check_contexts(ctxs)        # content checks (empty list = ok)
"""
import json
from typing import List, Literal
from core.logger import log

from json_repair import repair_json
from pydantic import BaseModel, Field, field_validator, model_validator, ValidationInfo


class Judgment(BaseModel):
    vote: Literal["approve", "reject"]
    score: int = Field(ge=0, le=100)
    reason: str

    @field_validator("vote", mode="before")
    @classmethod
    def _lowercase(cls, v):
        return v.lower() if isinstance(v, str) else v

    @model_validator(mode="after")
    def _vote_matches_score(self, info: ValidationInfo):
        if self.vote == "approve" and self.score < 60:
            log.warning("Vote changed from approve to reject (score %d) [%s]", self.score, info.context)
            self.vote = "reject"
        elif self.vote == "reject" and self.score >= 60:
            log.warning("Vote changed from reject to approve (score %d) [%s]", self.score, info.context)
            self.vote = "approve"
        return self

def parse_judgment(raw: str, source: str = "") -> Judgment:
    return Judgment.model_validate(json.loads(repair_json(raw)), context=source)


JUDGE_SYSTEM_PROMPT = """
You are a commonsense annotation evaluator. You receive an entity and an annotation made of a crime category, a crime subcategory, a brief_context and relation lists. You assess whether an annotation is coherent and derivable from the entity and the brief_context. Always read the entity TOGETHER with the brief_context: the entity name alone is not enough.

### CRITERIA
1. INTEGRITY: No empty required fields, gibberish, or corrupted text.
2. PLAUSIBILITY: the entity can plausibly play the role described in brief_context. The 'brief_context' field exists to introduce a criminal scenario that the entity text alone does not imply — this is expected and valid.
3. DERIVABILITY: crime_category/crime_subcategory must be plausibly derivable from a reasonable reading of the entity and the brief_context.
4. CONSISTENCY: the relation items are plausible for this entity in this context and do not contradict it. Check every item.

### EVALUATION RULES
- Do NOT reject because: the event seems innocent, criminality seems unlikely, or context is speculative but plausible.
- Reject if PLAUSIBILITY or DERIVABILITY clearly fails.
- Reject for CONSISTENCY only if the problems are widespread (e.g. about half of the items are clearly wrong). 
- Otherwise approve. One or two doubtful or wrong items are NOT a reason to reject: lower the score instead.

### SCORE (0-100, quality of the whole annotation)
- 90-100: all criteria met, every item plausible.
- 70-89: sound, with one or two weak or doubtful items.
- 60-69: acceptable, with several weak items or some wrong ones.
- 50-59: rejected, borderline: fixable with a few changes.
- 0-49: rejected, a criterion clearly fails.
Vote "reject" if and only if the score is below 60; otherwise vote "approve".

### OUTPUT SCHEMA (strict JSON object, no text before or after, no markdown fences)
{
    "vote": "approve" or "reject",
    "score": "integer",
    "reason": "'All criteria met.' if nothing is wrong; otherwise criterion name and the weak or wrong items, MAX 30 WORDS."
}
All keys and values must always be present."""


def build_messages(entity: str, prediction: dict) -> List[dict]:
    return [
        {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
        {"role": "user", "content": f"Entity: {entity}. "
                                    f"Annotation: {prediction}"},
    ]