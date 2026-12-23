"""Tool registration (WBS 07.20): native LangGraph tools, one set per agent. An agent is given
only its own tools, so it cannot call any other (WBS 07.20, OQ-35)."""

from datetime import date, datetime
from functools import wraps
from pathlib import Path

from langchain_core.tools import BaseTool, StructuredTool, ToolException

from app.tools.change_history import change_history
from app.tools.customer_context import customer_context
from app.tools.dated_terms import dated_terms
from app.tools.policy import policy

AGENT_TOOLS: dict[str, tuple[str, ...]] = {
    "AG-01": ("dated_terms", "customer_context"),
    "AG-02": ("customer_context", "policy"),
    "AG-03": ("change_history",),
}


def _as_tool_error(fn):
    """Turn a rejected input into an error message the agent can read, not a stack trace."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except ValueError as e:
            raise ToolException(str(e)) from None

    return wrapper


def tools_for(agent_id: str, data_dir: Path | None = None) -> list[BaseTool]:
    """The agent's tools. Each returns its result as a JSON-ready dict, and a bad input comes
    back to the agent as an error message."""
    if agent_id not in AGENT_TOOLS:
        raise ValueError(f"unknown agent {agent_id!r}")

    def terms(product_code: str, at: datetime, claim_words: list[str] | None = None) -> dict:
        """Terms version in force for a product on the interaction date, with its clauses.
        Pass claim_words to keep only clauses containing them."""
        return dated_terms(product_code, at, claim_words, data_dir).model_dump(mode="json")

    def customer(customer_id: str, at: datetime, lookback_days: int | None = None) -> dict:
        """Customer account record, vulnerability markers (active or expired on the interaction
        date) and contacts in the look-back window."""
        return customer_context(customer_id, at, lookback_days, data_dir).model_dump(mode="json")

    def policy_tool(policy_id: str, cue_types: list[str] | None = None) -> dict:
        """Steps or clauses of a policy: VP-01, CP-01 or CP-02."""
        return policy(policy_id, cue_types, data_dir).model_dump(mode="json")

    def changes(
        start: date,
        end: date,
        product: str | None = None,
        script: str | None = None,
        rep: str | None = None,
    ) -> dict:
        """Script, article, terms and training changes in a date window, oldest first."""
        return change_history(start, end, product, script, rep, data_dir).model_dump(mode="json")

    funcs = {
        "dated_terms": terms,
        "customer_context": customer,
        "policy": policy_tool,
        "change_history": changes,
    }
    return [
        StructuredTool.from_function(_as_tool_error(funcs[n]), name=n, handle_tool_error=True)
        for n in AGENT_TOOLS[agent_id]
    ]
