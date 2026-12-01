"""Deterministic evidence-grounded policy assistant.

This demo uses a local retrieval layer and explicit provenance. It deliberately
does not generate operational decisions or invent external facts.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PolicyChunk:
    source: str
    title: str
    text: str


CHUNKS = (
    PolicyChunk("ISO 27001:2022 A.5.15", "Access control", "Users should receive approved, least-privilege access. Provisioning must be traceable to an approved request."),
    PolicyChunk("ISO 27001:2022 A.5.26", "Incident response", "Emergency kill switches and escalation are required for blocked or failed automation actions."),
    PolicyChunk("ISO 27001:2022 A.8.15", "Logging", "Security events must be captured with timestamps, actor context, action status, and tamper-evident integrity checks."),
    PolicyChunk("ISO 27001:2022 A.8.16", "Monitoring", "Circuit breakers protect the environment from excessive actions and suspicious or repeated automation runs."),
    PolicyChunk("ISO 27001:2022 A.8.32", "Change management", "Retries must be idempotent so duplicate requests do not create duplicate provisioned identities."),
    PolicyChunk("PoC application guardrail", "Data handling", "PII must be masked in SIEM records. Secrets must not appear in logs or dashboard responses."),
)

STOPWORDS = {"a", "an", "and", "are", "for", "in", "is", "of", "the", "to", "what", "when", "which", "with"}


class PolicyRAG:
    def __init__(self) -> None:
        self.chunks = CHUNKS

    def answer(self, question: str) -> dict:
        query = set(re.findall(r"[a-z0-9]+", question.lower())) - STOPWORDS
        ranked = []
        for chunk in self.chunks:
            words = set(re.findall(r"[a-z0-9]+", (chunk.title + " " + chunk.text).lower()))
            score = len(query & words)
            if score:
                ranked.append((score, chunk))
        ranked.sort(key=lambda item: item[0], reverse=True)

        if not ranked:
            return {
                "answer": "No sufficiently grounded policy evidence was found. This question should be reviewed by an authorized GRC or security owner.",
                "confidence": "insufficient",
                "citations": [],
            }

        top = [chunk for _, chunk in ranked[:3]]
        answer = " ".join(chunk.text for chunk in top)
        return {
            "answer": answer,
            "confidence": "grounded",
            "citations": [{"source": chunk.source, "title": chunk.title} for chunk in top],
        }
