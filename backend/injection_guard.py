"""Application-layer checks for SQL, shell, and HTML injection attempts."""
from __future__ import annotations

import html
import re

SQL_PATTERNS = (
    r"(?i)(?:'|\"|`)?\s*(?:or|and)\s+[^\s]+\s*=\s*[^\s]+",
    r"(?i)\b(?:union\s+(?:all\s+)?select|drop\s+table|truncate\s+table|delete\s+from|insert\s+into|update\s+\w+\s+set)\b",
    r"(?:--|/\*|\*/|;\s*(?:select|drop|insert|delete|update|exec))",
)


class InjectionBlocked(ValueError):
    pass


def scan_untrusted_text(value: str, field_name: str = "input") -> str:
    if not isinstance(value, str):
        raise InjectionBlocked(f"{field_name} must be text")
    if any(re.search(pattern, value) for pattern in SQL_PATTERNS):
        raise InjectionBlocked(f"Potential SQL injection detected in {field_name}")
    if "<script" in value.lower() or "javascript:" in value.lower():
        raise InjectionBlocked(f"Potential script injection detected in {field_name}")
    return html.escape(value.strip())
