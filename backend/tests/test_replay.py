"""Record and replay at the model boundary (app/core/replay.py)."""

import pytest
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.prebuilt import create_react_agent

from app.core.replay import ReplayChatModel, ReplayMiss, replay_key
from app.tools.registry import tools_for


class ScriptedModel(BaseChatModel):
    """Stands in for Azure OpenAI: returns the scripted replies in order, counts its calls."""

    replies: list[AIMessage]
    calls: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        reply = self.replies[self.calls]
        self.calls += 1
        return ChatResult(generations=[ChatGeneration(message=reply)])


def _model(mode, tmp_path, inner=None, version="v1"):
    return ReplayChatModel(
        capability="MC-03", prompt_version=version, mode=mode, replay_dir=tmp_path, inner=inner
    )


PROMPT = [SystemMessage("Is this a complaint?"), HumanMessage("Why was I charged $12? Ridiculous.")]


def test_record_then_replay_without_a_model(tmp_path):
    inner = ScriptedModel(replies=[AIMessage("complaint: yes")])
    assert _model("record", tmp_path, inner).invoke(PROMPT).content == "complaint: yes"
    assert inner.calls == 1
    assert len(list((tmp_path / "MC-03").glob("*.json"))) == 1
    assert _model("replay", tmp_path).invoke(PROMPT).content == "complaint: yes"


def test_replay_fails_loudly_without_a_recording(tmp_path):
    with pytest.raises(ReplayMiss, match="LLM_MODE=record"):
        _model("replay", tmp_path).invoke(PROMPT)


def test_a_new_prompt_version_never_replays_an_old_reply(tmp_path):
    _model("record", tmp_path, ScriptedModel(replies=[AIMessage("yes")])).invoke(PROMPT)
    with pytest.raises(ReplayMiss):
        _model("replay", tmp_path, version="v2").invoke(PROMPT)


def test_key_ignores_ids_but_not_content():
    a = [
        AIMessage("", id="x1", tool_calls=[{"name": "t", "args": {"q": 1}, "id": "call_1"}]),
        ToolMessage("result", tool_call_id="call_1", name="t"),
    ]
    b = [
        AIMessage("", id="x2", tool_calls=[{"name": "t", "args": {"q": 1}, "id": "call_9"}]),
        ToolMessage("result", tool_call_id="call_9", name="t"),
    ]
    c = [
        AIMessage("", tool_calls=[{"name": "t", "args": {"q": 2}, "id": "call_1"}]),
        ToolMessage("result", tool_call_id="call_1", name="t"),
    ]
    assert replay_key("AG-01", "v1", a, []) == replay_key("AG-01", "v1", b, [])
    assert replay_key("AG-01", "v1", a, []) != replay_key("AG-01", "v1", c, [])
    assert replay_key("AG-01", "v1", a, []) != replay_key(
        "AG-01", "v1", a, [{"function": {"name": "t"}}]
    )


@pytest.mark.filterwarnings("ignore::DeprecationWarning")  # prebuilt loop is test scaffolding only
def test_an_agent_run_replays_with_its_real_tool_calls(tmp_path):
    """Record an AG-01-style run through a ReAct loop with the real tools, then replay it with no
    model: the same tool call runs again for real and the answer is the same."""
    question = HumanMessage(
        "Claim: 'there's an early cancellation fee of $100' on Gold, 11 Nov 2026."
    )
    call = {
        "name": "dated_terms",
        "id": "call_a",
        "args": {
            "product_code": "GLD",
            "at": "2026-11-11T10:42:05-06:00",
            "claim_words": ["cancellation fee"],
        },
    }
    scripted = ScriptedModel(
        replies=[
            AIMessage("", tool_calls=[call]),
            AIMessage("inaccurate: GLD_v3 §3.2 says $150"),
        ]
    )
    tools = tools_for("AG-01")

    def run(model):
        return create_react_agent(model, tools).invoke({"messages": [question]})["messages"]

    recorded = run(
        ReplayChatModel(
            capability="AG-01",
            prompt_version="v1",
            mode="record",
            replay_dir=tmp_path,
            inner=scripted,
        )
    )
    replayed = run(
        ReplayChatModel(capability="AG-01", prompt_version="v1", mode="replay", replay_dir=tmp_path)
    )
    assert scripted.calls == 2
    assert [m.type for m in replayed] == ["human", "ai", "tool", "ai"]
    assert replayed[-1].content == recorded[-1].content == "inaccurate: GLD_v3 §3.2 says $150"
    assert "GLD_v3" in replayed[2].content and "§3.2" in replayed[2].content
    assert replayed[2].content == recorded[2].content


def test_get_llm_modes(monkeypatch, tmp_path):
    from app.core import llm
    from app.core.config import settings

    monkeypatch.setattr(settings, "replay_dir", tmp_path)
    monkeypatch.setattr(settings, "llm_mode", "replay")
    m = llm.get_llm("AG-02", "v3")
    assert isinstance(m, ReplayChatModel) and m.mode == "replay" and m.inner is None
    monkeypatch.setattr(settings, "llm_mode", "demo")
    with pytest.raises(ValueError, match="live, record or replay"):
        llm.get_llm("AG-02", "v3")


def test_the_demo_default_is_live():
    from app.core.config import Settings

    assert Settings(_env_file=None).llm_mode == "live"
