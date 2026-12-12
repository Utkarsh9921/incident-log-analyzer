"""Step 8: Measurable token estimation and reduction metrics."""

from __future__ import annotations

import math
import re
from typing import Optional

from app.models.schemas import TokenMetrics


# Splits identifiers, punctuation, and whitespace cleanly for reproducible local token approximation
TOKEN_SPLIT_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)


def estimate_tokens(text: str) -> int:
    """
    Estimate LLM token count using a documented heuristic.

    Combines regex word/punctuation token count with character-length subword adjustment
    (~4 chars per token) so long identifiers, URLs, and stack traces are accounted for.
    """
    if not text or not text.strip():
        return 0
    regex_tokens = len(TOKEN_SPLIT_RE.findall(text))
    char_based = math.ceil(len(text) / 4.0)
    # Blend both approximations conservatively
    return max(1, round((regex_tokens * 0.6) + (char_based * 0.4)))


def compute_token_metrics(
    original_raw_text: str,
    condensed_summary_text: str,
    actual_prompt_tokens: Optional[int] = None,
    actual_completion_tokens: Optional[int] = None,
    actual_total_tokens: Optional[int] = None,
) -> TokenMetrics:
    """Compute original vs condensed estimated token counts and reduction percentage."""
    orig_tokens = estimate_tokens(original_raw_text)
    cond_tokens = estimate_tokens(condensed_summary_text)

    if orig_tokens <= 0:
        reduction = 0.0
    else:
        reduction = round(((orig_tokens - cond_tokens) / orig_tokens) * 100.0, 2)

    return TokenMetrics(
        original_estimated_tokens=orig_tokens,
        condensed_estimated_tokens=cond_tokens,
        token_reduction_percent=reduction,
        actual_provider_prompt_tokens=actual_prompt_tokens,
        actual_provider_completion_tokens=actual_completion_tokens,
        actual_provider_total_tokens=actual_total_tokens,
    )
