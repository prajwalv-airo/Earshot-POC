"""Policy (WBS 07.18, AG-02): the steps or clauses of a named policy: VP-01 (treatment of
vulnerable customers), CP-01 (complaint definition), CP-02 (complaint handling). Reads the repo
files (OQ-33). Policy text is data, never instructions."""

import re
from pathlib import Path

from app.schemas.common import RetrievalStep
from app.schemas.tools import Clause, CueType, PolicyResult
from app.tools.data import check_id, list_documents, read_document

CUE_TYPES = ("health", "life_event", "low_resilience", "low_capability")
_HEADER = re.compile(r"^#\s.*\b([A-Z]{2}-\d{2})\)\s*$")
_STEP = re.compile(r"^- (TP-\d+)\s+(.*)$")


def _sections(text: str) -> dict[str, list[Clause]]:
    """Split a policy file into sections by header, e.g. '# Complaint handling (CP-02)'."""
    out: dict[str, list[Clause]] = {}
    current = None
    for line in text.splitlines():
        if m := _HEADER.match(line):
            current = out.setdefault(m.group(1), [])
        elif current is not None and line.strip():
            line = line.strip()
            body = line.removeprefix("- ").strip()
            step = _STEP.match(line)
            cid = step.group(1) if step else None
            current.append((cid, step.group(2) if step else body))
    return {
        pid: [Clause(id=cid or f"{pid}.{i}", text=t) for i, (cid, t) in enumerate(items, 1)]
        for pid, items in out.items()
    }


def policy(
    policy_id: str,
    cue_types: list[str] | None = None,
    data_dir: Path | None = None,
) -> PolicyResult:
    """All steps or clauses of the policy. `cue_types` (health, life_event, low_resilience,
    low_capability) are checked and echoed, but do not filter: the policy text gives every cue
    type the same four steps. Which steps apply to the contact (TP-2 and TP-3 only for sales and
    plan changes) is in the returned text. Unknown policy: status not_found."""
    check_id(policy_id, "policy_id")
    bad = [c for c in cue_types or [] if c not in CUE_TYPES]
    if bad:
        raise ValueError(f"unknown cue types {bad}; expected any of {list(CUE_TYPES)}")
    cues: list[CueType] = list(dict.fromkeys(cue_types or []))  # type: ignore[arg-type]
    args = {"policy_id": policy_id}
    if cues:
        args["cue_types"] = ",".join(cues)

    def result(status, ref, **kw) -> PolicyResult:
        return PolicyResult(
            status=status,
            policy_id=policy_id,
            cue_types=cues,
            retrieval=RetrievalStep(step=1, tool="policy", arguments=args, result_ref=ref),
            **kw,
        )

    for path in list_documents("policies", data_dir):
        rel = f"02_documents/policies/{path.name}"
        items = _sections(read_document(rel, data_dir)).get(policy_id)
        if items:
            return result(
                "found",
                f"{policy_id}: {', '.join(i.id for i in items)}",
                items=items,
                source_path=rel,
            )
    return result("not_found", "policy not found", reason=f"no policy {policy_id}")
