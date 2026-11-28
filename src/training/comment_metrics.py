"""Parse extra solve info from the csTimer comment field.

Format: "memo_score,exec_score,dnf_reason", for example "4,3" or
"2,1,exec - 1 move off". Scores are integers from 1 to 5. Any part may be
left empty.
"""

import re

import pandas as pd

from src.cube_utils.config_manager import load_config


COLUMNS = ["comment", "memo_score", "exec_score", "dnf_reason"]

PATTERN = re.compile(r"\s*([1-5]?)\s*,\s*([1-5]?)\s*(?:,(.*))?", re.DOTALL)

# Allowed DNF reasons. While the list is empty, any reason is accepted.
DNF_REASONS = {
    reason.strip().lower(): reason.strip()
    for reason in load_config().get("dnf_reasons", [])
}


def parse_comment(comment: str) -> dict:
    """Parse one comment. Unrecognised parts are left empty."""

    result = dict.fromkeys(COLUMNS)
    result["comment"] = comment

    if not comment.strip():
        return result

    match = PATTERN.fullmatch(comment)

    if not match:
        print(f"Comment not in score format, kept as text only: {comment!r}")
        return result

    memo_score, exec_score, reason = match.groups()

    result["memo_score"] = int(memo_score) if memo_score else None
    result["exec_score"] = int(exec_score) if exec_score else None

    reason = (reason or "").strip()

    if reason and DNF_REASONS:
        if reason.lower() not in DNF_REASONS:
            print(f"Unknown DNF reason: {reason!r}")
        reason = DNF_REASONS.get(reason.lower(), "")

    result["dnf_reason"] = reason or None

    return result


def add_comment_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Replace the comment column with the comment and its parsed columns."""

    comments = df["comment"].fillna("").astype(str)

    metrics = pd.DataFrame(
        [parse_comment(comment) for comment in comments],
        index=df.index,
        columns=COLUMNS,
    )

    # Nullable integers, so missing scores do not turn the others into floats
    scores = ["memo_score", "exec_score"]
    metrics[scores] = metrics[scores].astype("Int64")

    # The new columns go last
    return pd.concat([df.drop(columns="comment"), metrics], axis=1)
