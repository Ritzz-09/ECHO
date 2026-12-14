from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class ContradictionCandidate:
    category: str
    severity: str  # HIGH, MEDIUM, LOW
    confidence: float
    fingerprint: str
    affected_evidence_ids: List[str]
    conflicting_values: List[Dict[str, Any]]
    source_locations: List[str]
    explanation: str
