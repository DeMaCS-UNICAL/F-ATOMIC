"""
Clean the generated contexts before the judges evaluate them.

Input : the JSONL written by generate_contexts.py (last "ok" record of each entity)
Output: <out>.csv          one row per kept entity and context, list fields as JSON strings
        <out>_report.json  what was removed or relabelled, and why

Items over the length or count limits are kept and listed in the `problems` column.

    python code/objects/clean.py --input experiments/objects/results/generated_contexts.jsonl \
        --out experiments/objects/results/cleaned_contexts
"""
import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from objects.generation_prompt import (GENERIC_TERMS, RELATION_FIELDS, TAXONOMY,
                                       ObjectContext, check_contexts)

# Only unambiguous LLM filler: words such as "illegal" are legitimate in this domain.
FILLER = re.compile(r"\b(as an ai|ai model|i don't know|i cannot|depends on context|not applicable)\b")
PLACEHOLDERS = {"", "n/a", "none", "null", "unknown"}

# Off-taxonomy labels, from analysis/events/clean_generated_events.ipynb.
SUBCATEGORY_ALIASES = {
    "Sexual Offenses": "Sexual Offense",
    "Stalking": "Assault",
    "Extortion": "Robbery",
    "Torture": "Assault",
    "Threatening Communications": "Assault",
    "Witness Intimidation": "Obstruction of Justice",
    "Insurance Fraud": "Fraud",
    "Insider Trading": "Fraud",
    "Counterfeiting": "Fraud",
    "Planning a Cyber Attack": "Hacking",
    "Weapon Offense": "Weapon Smuggling",
    "Weapon Possession": "Weapon Smuggling",
    "Gang Activity": "Racketeering",
    "Terrorism": "Racketeering",
    "Animal Fighting": "Racketeering",
    "Dog Fighting": "Racketeering",
    "Animal Trafficking": "Human Trafficking",
    "Wildlife Trafficking": "Human Trafficking",
    "Animal Cruelty": "Racketeering",
    "Cruelty to Animals": "Racketeering",
    "Organized Crimes": "Racketeering",
}

# subcategory (lowercase) -> (category, canonical subcategory)
SUBCATEGORIES = {s.lower(): (c, s) for c, subs in TAXONOMY.items() for s in subs}
SUBCATEGORIES.update({alias.lower(): SUBCATEGORIES[target.lower()]
                      for alias, target in SUBCATEGORY_ALIASES.items()})


def is_latin(text: str) -> bool:
    return all(unicodedata.name(ch, "").startswith("LATIN") for ch in text if ch.isalpha())


def clean_items(items, entity: str, field: str, removed: Counter) -> list:
    name = re.escape(entity.replace("_", " ").lower())
    echo = re.compile(rf"\b{name}(s|es)?\b")  # whole word: "car" must not remove "cardboard"
    kept = []
    for item in items:
        value = " ".join(item.split()).strip(" .,;").lower()
        if value in PLACEHOLDERS or FILLER.search(value):
            reason = "empty or filler"
        elif not is_latin(value):
            reason = "non-latin characters"
        elif value in GENERIC_TERMS:
            reason = "generic term"
        elif echo.search(value):
            reason = "repeats the entity name"
        elif value in kept:
            reason = "duplicate"
        else:
            kept.append(value)
            continue
        removed[f"{field}: {reason}"] += 1
    return kept


def clean_context(context: dict, entity: str, removed_items: Counter, removed_contexts: Counter,
                  remapped: Counter):
    """Return a cleaned ObjectContext, or None if the whole context must be dropped."""
    data = ObjectContext.model_validate(context).model_dump()

    # The category is derived from the subcategory, whatever the model wrote.
    original = (data["crime_category"].strip(), data["crime_subcategory"].strip())
    category, subcategory = SUBCATEGORIES.get(original[1].lower(), (None, None))
    if category is None:
        removed_contexts[f"unmapped subcategory: {original[1]}"] += 1
        return None

    brief = " ".join(data["brief_context"].split())
    if brief.lower() in PLACEHOLDERS or FILLER.search(brief.lower()) or not is_latin(brief):
        removed_contexts["unusable brief_context"] += 1
        return None

    for field in RELATION_FIELDS:
        data[field] = clean_items(data[field], entity, field, removed_items)
    if not any(data[field] for field in RELATION_FIELDS):
        removed_contexts["no relation items left"] += 1
        return None

    if (original[0].lower(), original[1].lower()) != (category.lower(), subcategory.lower()):
        remapped[f"{original[0]} / {original[1]} -> {category} / {subcategory}"] += 1
    data.update(crime_category=category, crime_subcategory=subcategory, brief_context=brief)
    return ObjectContext.model_validate(data)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True, help="JSONL written by generate_contexts.py")
    ap.add_argument("--out", required=True, help="output prefix")
    args = ap.parse_args()

    last = {}  # a re-run appends a new record for retried entities
    with open(args.input, encoding="utf-8") as source:
        for line in source:
            if line.strip():
                record = json.loads(line)
                last[record["entity"]] = record

    rows = []
    stats, removed_items, removed_contexts, remapped = Counter(), Counter(), Counter(), Counter()
    for entity, record in last.items():
        if record["status"] != "ok":
            stats[f"entities skipped: {record['status']}"] += 1
            continue
        if not record["contexts"]:
            stats["entities with empty list"] += 1
            continue
        kept = []
        for index, context in enumerate(record["contexts"]):
            stats["contexts read"] += 1
            cleaned = clean_context(context, entity, removed_items, removed_contexts, remapped)
            if cleaned:
                kept.append((index, cleaned))
        problems = json.dumps(check_contexts([c for _, c in kept], entity), ensure_ascii=False)
        for index, context in kept:
            row = {"entity": entity, "context_idx": index, **context.model_dump()}
            for field in RELATION_FIELDS:
                row[field] = json.dumps(row[field], ensure_ascii=False)
            rows.append(dict(row, problems=problems))
    stats["contexts kept"] = len(rows)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    columns = ["entity", "context_idx", "crime_category", "crime_subcategory", "brief_context",
               *RELATION_FIELDS, "problems"]
    pd.DataFrame(rows, columns=columns).to_csv(out.with_suffix(".csv"), index=False)
    report = {"stats": dict(stats), "removed_contexts": dict(removed_contexts),
              "removed_items": dict(removed_items), "remapped_labels": dict(remapped)}
    out.with_name(out.stem + "_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
