"""The bounded tool loop AG-02 and AG-03 share, built the way AG-01's is: model and tools take
turns until the typed submit tool is called or the step limit is reached."""

import json
import re

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from app.schemas.common import RetrievalStep

STEP_LIMIT = 12  # LangGraph steps: each model reply and each round of tool calls is one


def run_loop(
    model: BaseChatModel,
    tools: list[BaseTool],
    prompt: list[BaseMessage],
    submit: str,
    messages: list[BaseMessage],
) -> None:
    """Run until `submit` is called or the model stops calling tools. `messages` is filled as
    the run goes, so a run that fails part-way still has its retrieval trail."""
    bound = model.bind_tools(tools)

    def agent(state: MessagesState):
        return {"messages": [bound.invoke(state["messages"])]}

    def after_agent(state: MessagesState):
        return "tools" if state["messages"][-1].tool_calls else END

    def after_tools(state: MessagesState):
        last_reply = next(m for m in reversed(state["messages"]) if isinstance(m, AIMessage))
        return END if any(c["name"] == submit for c in last_reply.tool_calls) else "agent"

    graph = StateGraph(MessagesState)
    graph.add_node("agent", agent)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", after_agent, ["tools", END])
    graph.add_conditional_edges("tools", after_tools, ["agent", END])
    for state in graph.compile().stream(
        {"messages": prompt}, {"recursion_limit": STEP_LIMIT}, stream_mode="values"
    ):
        messages[:] = state["messages"]


def submission(messages: list[BaseMessage], submit: str) -> tuple[int, dict]:
    """The one submit call: where it is in the run, and its arguments."""
    calls = [
        (i, c["args"])
        for i, m in enumerate(messages)
        if isinstance(m, AIMessage)
        for c in m.tool_calls
        if c["name"] == submit
    ]
    if len(calls) != 1:
        raise ValueError(f"the run ended with {len(calls)} {submit} calls, not one")
    return calls[0]


def _result(message: ToolMessage) -> dict | None:
    """A tool's typed result, or None when it answered with an error."""
    try:
        out = json.loads(message.content)
    except (TypeError, ValueError):
        return None
    return out if isinstance(out, dict) and "retrieval" in out else None


def results(messages: list[BaseMessage], tool: str) -> list[dict]:
    """Every typed result `tool` returned in these messages."""
    return [
        out
        for m in messages
        if isinstance(m, ToolMessage) and m.name == tool and (out := _result(m))
    ]


def trail(messages: list[BaseMessage], submit: str) -> list[RetrievalStep]:
    """Every retrieval of the run, in order, failed ones included (NFR-005)."""
    calls = {c["id"]: c for m in messages if isinstance(m, AIMessage) for c in m.tool_calls}
    steps: list[RetrievalStep] = []
    for m in messages:
        if not isinstance(m, ToolMessage) or m.name == submit:
            continue
        n = len(steps) + 1
        if out := _result(m):
            steps.append(RetrievalStep(**{**out["retrieval"], "step": n}))
        else:
            args = calls.get(m.tool_call_id, {}).get("args", {})
            steps.append(
                RetrievalStep(
                    step=n,
                    tool=m.name or "unknown",
                    arguments={k: str(v) for k, v in args.items()},
                    result_ref=str(m.content),
                )
            )
    return steps


def find_quote(text: str, quote: str) -> str | None:
    """The turn's own words for `quote`: word for word, except that a model may recapitalise
    the first letter. None when the turn does not say it (NFR-003)."""
    if not quote:
        return None
    first, rest = quote[0], re.escape(quote[1:])
    either = re.escape(first.lower()) + "|" + re.escape(first.upper())
    found = re.search(rf"(?<!\w)(?:{either}){rest}(?!\w)", text)
    return found.group(0) if found else None
