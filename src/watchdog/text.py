from __future__ import annotations

import re

from watchdog.models import CopyMatch


def find_copy_matches(patterns: list[str], surface_text: str) -> list[CopyMatch]:
    """Find configured phrases without interpreting them as regular expressions."""
    matches: list[CopyMatch] = []
    for pattern in patterns:
        match = re.search(re.escape(pattern), surface_text, flags=re.IGNORECASE)
        if match:
            start = max(0, match.start() - 40)
            end = min(len(surface_text), match.end() + 40)
            snippet = " ".join(surface_text[start:end].split())
            matches.append(CopyMatch(pattern=pattern, snippet=f"...{snippet}..."))
    return matches
