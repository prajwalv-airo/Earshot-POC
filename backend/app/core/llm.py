"""Azure OpenAI chat model, built lazily so tests and replay never need credentials."""

from functools import lru_cache

from app.core.config import settings


@lru_cache
def get_llm():
    if settings.llm_mode != "live":
        raise RuntimeError("LLM_MODE is not 'live': use pinned outputs from data/replay")
    from langchain_openai import AzureChatOpenAI

    return AzureChatOpenAI(
        azure_endpoint=settings.azure_openai_endpoint,
        api_key=settings.azure_openai_api_key,
        api_version=settings.azure_openai_api_version,
        azure_deployment=settings.azure_openai_deployment,
        temperature=0,
    )
