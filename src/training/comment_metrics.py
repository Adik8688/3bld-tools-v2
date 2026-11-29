"""Parse extra solve info from the csTimer comment field.

Format: "memo_score,exec_score,dnf_term", for example "4,3" or
"2,1,memo - tracking". Scores are integers from 1 to 5. Any part may be
left empty.

DNF terms ("category - name") and their definitions are listed under
"dnf_reasons" in config.json. A term is stored as dnf_category (the part
before " - ") and dnf_reason (its definition).
"""

import re

import pandas as pd

from src.cube_utils.config_manager import load_config


COLUMNS = ["comment", "memo_score", "exec_score", "dnf_category", "dnf_reason"]

PATTERN = re.compile(r"\s*([1-5]?)\s*,\s*([1-5]?)\s*(?:,(.*))?", re.DOTALL)

def normalize(term: str) -> str:
    """Make term matching ignore case and extra spaces."""

    return " ".join(term.split()).lower()


def load_dnf_terms() -> dict:
    """Map each configured term to its (category, reason)."""

    terms = {}

    for entry in load_config().get("dnf_reasons", []):
        category, name = entry["term"].split(" - ", 1)
        # Until a definition is written, the name stands in for it
        reason = entry.get("definition", "").strip() or name
        terms[normalize(entry["term"])] = (category, reason)

    return terms


DNF_TERMS = load_dnf_terms()


def parse_comment(comment: str, warn: bool = True) -> dict:
    """Parse one comment. Unrecognised parts are left empty."""

    result = dict.fromkeys(COLUMNS)
    result["comment"] = comment

    if not comment.strip():
        return result

    match = PATTERN.fullmatch(comment)

    if not match:
        if warn:
            print(f"Comment not in score format, kept as text only: {comment!r}")
        return result

    memo_score, exec_score, term = match.groups()

    result["memo_score"] = int(memo_score) if memo_score else None
    result["exec_score"] = int(exec_score) if exec_score else None

    term = (term or "").strip()

    if term:
        if normalize(term) in DNF_TERMS:
            result["dnf_category"], result["dnf_reason"] = DNF_TERMS[normalize(term)]
        elif warn:
            print(f"Unknown DNF term: {term!r}")

    return result


def add_comment_metrics(df: pd.DataFrame, warn: bool = True) -> pd.DataFrame:
    """Replace the comment column with the comment and its parsed columns."""

    comments = df["comment"].fillna("").astype(str)

    metrics = pd.DataFrame(
        [parse_comment(comment, warn) for comment in comments],
        index=df.index,
        columns=COLUMNS,
    )

    # Nullable integers, so missing scores do not turn the others into floats
    scores = ["memo_score", "exec_score"]
    metrics[scores] = metrics[scores].astype("Int64")

    # The new columns go last
    return pd.concat([df.drop(columns=COLUMNS, errors="ignore"), metrics], axis=1)
