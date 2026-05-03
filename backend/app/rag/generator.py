"""LLM generator — handles all LLM provider calls with cost tracking

Each provider method returns (text, prompt_tokens, completion_tokens).
Cost calculation is done in the pipeline, not here.
"""

import logging
from openai import OpenAI as OpenAI_Client
import google.generativeai as genai

from ..config import settings

logger = logging.getLogger(__name__)


def call_llm(question: str, context: str, provider: str = "deepseek") -> tuple:
    """Call an LLM and return (response_text, prompt_tokens, completion_tokens)

    Args:
        question: User's question
        context: Retrieved document context
        provider: "deepseek", "gemini", or "claude"

    Returns:
        (answer_text, prompt_tokens, completion_tokens)
    """
    prompt = (
        "You are a helpful assistant answering questions based on the provided context. "
        "Answer concisely and accurately using only the information in the context. "
        "If the context doesn't contain enough information to answer fully, say so.\n\n"
        f"Context:\n{context}\n\n"
        f"Question: {question}\n\n"
        "Answer:"
    )

    if provider == "deepseek":
        return _call_deepseek(prompt)
    elif provider == "gemini":
        return _call_gemini(prompt)
    elif provider == "claude":
        return _call_claude(prompt)
    else:
        raise ValueError(f"Unknown LLM provider: {provider}. Supported: deepseek, gemini, claude")


def _call_deepseek(prompt: str) -> tuple:
    """Call DeepSeek via OpenAI-compatible API"""
    if not settings.DEEPSEEK_API_KEY:
        raise ValueError("DEEPSEEK_API_KEY not set. Set it in your .env file.")

    client = OpenAI_Client(
        api_key=settings.DEEPSEEK_API_KEY,
        base_url="https://api.deepseek.com/v1"
    )
    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=1024,
    )
    usage = response.usage
    return (
        response.choices[0].message.content,
        usage.prompt_tokens if usage else 0,
        usage.completion_tokens if usage else 0,
    )


def _call_gemini(prompt: str) -> tuple:
    """Call Gemini via google-generativeai SDK"""
    if not settings.GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY not set. Set it in your .env file.")

    genai.configure(api_key=settings.GEMINI_API_KEY)
    model = genai.GenerativeModel("gemini-2.5-flash-lite")
    response = model.generate_content(prompt)
    text = response.text or ""

    # Gemini doesn't expose token counts easily; estimate from char length
    prompt_tokens = len(prompt) // 4
    completion_tokens = len(text) // 4
    return text, prompt_tokens, completion_tokens


def _call_claude(prompt: str) -> tuple:
    """Call Claude via Anthropic API (OpenAI-compatible endpoint)"""
    if not settings.ANTHROPIC_API_KEY:
        raise ValueError("ANTHROPIC_API_KEY not set. Set it in your .env file.")

    client = OpenAI_Client(
        api_key=settings.ANTHROPIC_API_KEY,
        base_url="https://api.anthropic.com/v1",
    )
    response = client.chat.completions.create(
        model="claude-sonnet-4-20250514",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=1024,
    )
    usage = response.usage
    return (
        response.choices[0].message.content,
        usage.prompt_tokens if usage else 0,
        usage.completion_tokens if usage else 0,
    )
