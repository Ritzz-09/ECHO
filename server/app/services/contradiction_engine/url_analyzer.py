from __future__ import annotations

from collections import defaultdict
from itertools import combinations
from typing import Dict, List
from urllib.parse import urlparse

from rapidfuzz import fuzz

from app.models.entity import ExtractedEntity
from app.models.evidence import EvidenceFile
from app.services.contradiction_engine.types import ContradictionCandidate


def analyze_url_and_domain_inconsistencies(
    files: List[EvidenceFile],
    entities: List[ExtractedEntity],
) -> List[ContradictionCandidate]:
    """
    Detect URL/domain variations, redirect indicators, and lookalike domains
    using only extracted text/entities. Never visits or executes URLs.
    """
    ev_map = {f.id: f for f in files}
    urls = [e for e in entities if e.entity_type == "URL"]
    domains = [e for e in entities if e.entity_type == "DOMAIN"]

    results: List[ContradictionCandidate] = []
    seen_fp = set()

    # 1. Redirect parameters or mixed HTTP/HTTPS for same domain
    urls_by_domain: Dict[str, List[ExtractedEntity]] = defaultdict(list)
    for u in urls:
        parsed = urlparse(u.normalized_value)
        host = (parsed.hostname or "").lower()
        if host:
            urls_by_domain[host].append(u)
        if any(k in (parsed.query or "").lower() for k in ("redirect=", "next=", "url=", "target=")):
            fp = f"URL_REDIRECT::{u.evidence_id}::{u.normalized_value}"
            if fp not in seen_fp:
                seen_fp.add(fp)
                f = ev_map[u.evidence_id]
                results.append(
                    ContradictionCandidate(
                        category="URL_DOMAIN_INCONSISTENCY",
                        severity="MEDIUM",
                        confidence=0.82,
                        fingerprint=fp,
                        affected_evidence_ids=[u.evidence_id],
                        conflicting_values=[
                            {
                                "evidence_id": u.evidence_id,
                                "evidence_filename": f.original_filename,
                                "field": "url_redirect_indicator",
                                "raw_value": u.raw_value,
                                "normalized_value": u.normalized_value,
                                "source_location": u.source_location,
                            }
                        ],
                        source_locations=[u.source_location or "document"],
                        explanation=(
                            f"URL '{u.raw_value}' in '{f.original_filename}' contains a redirect query parameter. "
                            "Do not open the URL; inspect its target safely."
                        ),
                    )
                )

    for host, ulist in urls_by_domain.items():
        schemes = {urlparse(u.normalized_value).scheme.lower() for u in ulist}
        paths = {urlparse(u.normalized_value).path or "/" for u in ulist}
        if len(schemes) > 1 or len(paths) > 1:
            ev_ids = sorted({u.evidence_id for u in ulist})
            fp = f"URL_VAR::{host}::{'_'.join(ev_ids)}"
            if fp not in seen_fp:
                seen_fp.add(fp)
                results.append(
                    ContradictionCandidate(
                        category="URL_DOMAIN_INCONSISTENCY",
                        severity="LOW",
                        confidence=0.80,
                        fingerprint=fp,
                        affected_evidence_ids=ev_ids,
                        conflicting_values=[
                            {
                                "evidence_id": u.evidence_id,
                                "evidence_filename": ev_map[u.evidence_id].original_filename,
                                "field": "url_variation",
                                "raw_value": u.raw_value,
                                "normalized_value": u.normalized_value,
                                "source_location": u.source_location,
                            }
                            for u in ulist[:4]
                        ],
                        source_locations=[u.source_location or "document" for u in ulist[:4]],
                        explanation=(
                            f"Multiple URL variations were recorded for domain '{host}' across incident artifacts."
                        ),
                    )
                )

    # 2. Lookalike / divergent domains across communications (RapidFuzz)
    distinct_domains: Dict[str, List[ExtractedEntity]] = defaultdict(list)
    for d in domains:
        distinct_domains[d.normalized_value].append(d)

    for dom_a, dom_b in combinations(sorted(distinct_domains.keys()), 2):
        sim = fuzz.ratio(dom_a, dom_b)
        if 72 <= sim < 100:
            ea = distinct_domains[dom_a][0]
            eb = distinct_domains[dom_b][0]
            ev_ids = sorted({ea.evidence_id, eb.evidence_id})
            fp = f"DOM_SIM::{dom_a}::{dom_b}"
            if fp not in seen_fp:
                seen_fp.add(fp)
                results.append(
                    ContradictionCandidate(
                        category="URL_DOMAIN_INCONSISTENCY",
                        severity="MEDIUM",
                        confidence=round(sim / 100.0 * 0.85, 2),
                        fingerprint=fp,
                        affected_evidence_ids=ev_ids,
                        conflicting_values=[
                            {
                                "evidence_id": ea.evidence_id,
                                "evidence_filename": ev_map[ea.evidence_id].original_filename,
                                "field": "domain",
                                "raw_value": dom_a,
                                "normalized_value": dom_a,
                                "source_location": ea.source_location,
                            },
                            {
                                "evidence_id": eb.evidence_id,
                                "evidence_filename": ev_map[eb.evidence_id].original_filename,
                                "field": "domain",
                                "raw_value": dom_b,
                                "normalized_value": dom_b,
                                "source_location": eb.source_location,
                            },
                        ],
                        source_locations=[ea.source_location or "doc", eb.source_location or "doc"],
                        explanation=(
                            f"Domains '{dom_a}' and '{dom_b}' are visually/textually similar ({sim}% similarity) "
                            "and may indicate lookalike domain spoofing or variation. Warning only, not proof."
                        ),
                    )
                )

    return results
