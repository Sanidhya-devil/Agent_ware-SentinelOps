"""LLM client interfaces for SentinelOps."""

from .mock import MockLLMClient

def get_gemini_client():
    from .gemini import GeminiClient
    return GeminiClient

__all__ = ["MockLLMClient", "get_gemini_client"]
