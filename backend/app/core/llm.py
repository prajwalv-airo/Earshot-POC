"""The chat model for a capability, in the mode LLM_MODE sets.

  live    Azure OpenAI (the app and the demo)
  record  Azure OpenAI, and every reply saved to data/replay/ (to make test recordings)
  replay  saved replies only, no model and no credentials (tests and CI)

Agents and model calls ask for their model with their capability id and prompt version, e.g.
get_llm("AG-01", "v1"), so recordings stay apart and a changed prompt never replays an old reply.
"""

from functools import lru_cache

from langchain_core.language_models import BaseChatModel

from app.core.config import settings
from app.core.replay import ReplayChatModel


@lru_cache
def _azure() -> BaseChatModel:
    from langchain_openai import AzureChatOpenAI

    return AzureChatOpenAI(
        azure_endpoint=settings.azure_openai_endpoint,
        api_key=settings.azure_openai_api_key,
        api_version=settings.azure_openai_api_version,
        azure_deployment=settings.azure_openai_deployment,
        # No temperature: the deployed model accepts only its default. Results are checked in
        # code and pinned by recordings instead.
        timeout=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,  # retries with backoff, e.g. on Azure rate limits
    )


def get_llm(capability: str, prompt_version: str) -> BaseChatModel:
    mode = settings.llm_mode
    if mode == "live":
        return _azure()
    if mode in ("record", "replay"):
        return ReplayChatModel(
            capability=capability,
            prompt_version=prompt_version,
            mode=mode,
            replay_dir=settings.replay_dir,
            inner=_azure() if mode == "record" else None,
        )
    raise ValueError(f"LLM_MODE must be live, record or replay, not {mode!r}")
