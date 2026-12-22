"""Recorded model calls, for testing agents and model calls without a model.

ReplayChatModel stands in for the chat model at the model boundary. Each call is keyed by the
capability (e.g. AG-01), the prompt version, and a hash of the messages and tool schemas sent:

  record  call the real model and save the reply to data/replay/<capability>/<key>.json
  replay  return the saved reply; never call a model; fail loudly if there is none

Tools are not recorded: they are deterministic and run for real, so replaying an agent's model
replies reproduces its whole run, tool calls included. The demo runs live (LLM_MODE=live); this
is for tests and CI.

The key leaves out message and tool-call ids (they are random per call), so a recording made once
replays on every later run with the same prompt, inputs and tools. Change the prompt and bump its
version: old recordings then simply stop matching.
"""

import hashlib
import json
from pathlib import Path
from typing import Any, Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    ToolMessage,
    message_to_dict,
    messages_from_dict,
)
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool


class ReplayMiss(LookupError):
    """Replay mode found no recording for this call."""


def _normalise(message: BaseMessage) -> dict[str, Any]:
    """The parts of a message that decide the model's reply; ids are left out."""
    out: dict[str, Any] = {"type": message.type, "content": message.content}
    if isinstance(message, AIMessage) and message.tool_calls:
        out["tool_calls"] = [{"name": c["name"], "args": c["args"]} for c in message.tool_calls]
    if isinstance(message, ToolMessage):
        out["name"] = message.name
    return out


def replay_key(
    capability: str, prompt_version: str, messages: list[BaseMessage], tools: list[dict]
) -> str:
    payload = {
        "capability": capability,
        "prompt_version": prompt_version,
        "messages": [_normalise(m) for m in messages],
        "tools": tools,
    }
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class ReplayChatModel(BaseChatModel):
    """Records or replays the replies of `inner` for one capability and prompt version."""

    capability: str
    prompt_version: str
    mode: Literal["record", "replay"]
    replay_dir: Path
    inner: BaseChatModel | None = None

    @property
    def _llm_type(self) -> str:
        return "earshot-replay"

    def bind_tools(self, tools, **kwargs):
        return self.bind(tools=[convert_to_openai_tool(t) for t in tools], **kwargs)

    def _path(self, key: str) -> Path:
        return self.replay_dir / self.capability / f"{key}.json"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        tools = kwargs.pop("tools", None) or []
        key = replay_key(self.capability, self.prompt_version, messages, tools)
        path = self._path(key)

        if self.mode == "replay":
            if not path.exists():
                raise ReplayMiss(
                    f"No recording for {self.capability} prompt {self.prompt_version} "
                    f"(key {key[:12]}). Record it with LLM_MODE=record."
                )
            record = json.loads(path.read_text(encoding="utf-8"))
            reply = messages_from_dict([record["output"]])[0]
            return ChatResult(generations=[ChatGeneration(message=reply)])

        if self.inner is None:
            raise RuntimeError("record mode needs the real model as `inner`")
        model = self.inner.bind_tools(tools, **kwargs) if tools else self.inner
        reply = model.invoke(messages, stop=stop)
        record = {
            "capability": self.capability,
            "prompt_version": self.prompt_version,
            "key": key,
            "model": getattr(self.inner, "deployment_name", None) or self.inner._llm_type,
            "tools": [t["function"]["name"] for t in tools],
            "input": [_normalise(m) for m in messages],
            "output": message_to_dict(reply),
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(record, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return ChatResult(generations=[ChatGeneration(message=reply)])
