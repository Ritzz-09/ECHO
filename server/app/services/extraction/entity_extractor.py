from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import List, Optional, Tuple
from urllib.parse import urlparse

from app.services.evidence.processors import ProcessorOutput, TextSegment
from app.services.extraction.timestamp_utils import parse_timestamp_string


@dataclass
class ExtractedEntityCandidate:
    entity_type: str
    raw_value: str
    normalized_value: str
    confidence: float
    extraction_method: str
    source_location: Optional[str]
    needs_review: bool = False


@lru_cache(maxsize=1)
def _load_spacy_nlp():
    try:
        import spacy

        try:
            return spacy.load("en_core_web_sm")
        except OSError:
            return None
    except Exception:
        return None


PHONE_RE = re.compile(
    r"(?<!\d)(?:\+\d{1,3}[\s.-]?)?(?:\(\d{2,5}\)[\s.-]?)?\d{3,5}[\s.-]?\d{3,5}(?:[\s.-]?\d{2,5})?(?!\d)"
)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
URL_RE = re.compile(r"\bhttps?://[^\s<>\"'\)\]]+", re.IGNORECASE)
DOMAIN_RE = re.compile(
    r"\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+(?:com|org|net|in|co|io|info|biz|example|gov|edu|bank)\b",
    re.IGNORECASE,
)
TXN_RE = re.compile(
    r"\b(?:TXN|UTR|IMPS|NEFT|RTGS|REF|PAY)(?:(?:[-_/:][A-Z0-9]{2,})+|[A-Z0-9]{5,})\b",
    re.IGNORECASE,
)
UPI_RE = re.compile(
    r"\b[a-zA-Z0-9._-]{2,64}@(?:exampleupi|oksbi|okicici|okaxis|okhdfcbank|ybl|paytm|ibl|axl|upi)\b",
    re.IGNORECASE,
)
ACCOUNT_RE = re.compile(
    r"\b(?:A/?C|ACCT|Account(?:\s+No\.?|\s+Number)?)\s*[:#-]?\s*([A-Z0-9*Xx-]{6,22})\b",
    re.IGNORECASE,
)
AMOUNT_RE = re.compile(
    r"(?:(INR|Rs\.?|USD|EUR|GBP|₹|\$|€|£)\s*([0-9]{1,3}(?:,[0-9]{2,3})*(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?))",
    re.IGNORECASE,
)
TIMESTAMP_RE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}(?::\d{2})?(?:\s*(?:IST|UTC|GMT|EST|PST|Z|[+-]\d{2}:?\d{2}))?|"
    r"\d{2}[/-]\d{2}[/-]\d{4}\s+\d{2}:\d{2}(?::\d{2})?(?:\s*(?:IST|UTC|GMT))?|"
    r"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun),\s+\d{1,2}\s+[A-Za-z]{3}\s+\d{4}\s+\d{2}:\d{2}:\d{2}\s+[+-]\d{4})\b",
    re.IGNORECASE,
)
DATE_RE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4}|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4})\b",
    re.IGNORECASE,
)
LABEL_PERSON_RE = re.compile(
    r"\b(?:Beneficiary\s+Name|Customer\s+Name|Caller\s+Name|Agent\s+Name|Sender\s+Name|Victim)\s*[:=-]\s*([A-Z][A-Za-z .'-]{2,50})",
    re.IGNORECASE,
)
LABEL_ORG_RE = re.compile(
    r"\b(?:Bank|Organization|Organisation|Company|Merchant|Platform)\s*[:=-]\s*([A-Za-z0-9 .&'-]{3,60})",
    re.IGNORECASE,
)
IP_RE = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b"
)
SOCIAL_HANDLE_RE = re.compile(
    r"(?:(?<!\w)@[A-Za-z][A-Za-z0-9_]{2,30}\b|\b(?:t\.me|telegram\.me|instagram\.com|x\.com|twitter\.com)/([A-Za-z0-9_.]{3,32}))",
    re.IGNORECASE,
)


def normalize_phone(raw: str) -> Optional[str]:
    cleaned = raw.strip()
    # Reject things that look like dates or transaction amounts or years
    if re.search(r"\d{4}-\d{2}-\d{2}", cleaned) or "." in cleaned:
        return None
    digits = re.sub(r"\D", "", cleaned)
    if len(digits) < 10 or len(digits) > 13:
        return None
    if cleaned.startswith("+"):
        return f"+{digits}"
    if len(digits) == 10 and digits[0] in {"6", "7", "8", "9"}:
        return f"+91{digits}"
    if len(digits) == 11 and digits.startswith("0") and digits[1] in {"6", "7", "8", "9"}:
        return f"+91{digits[1:]}"
    if len(digits) == 12 and digits.startswith("91"):
        return f"+{digits}"
    return digits


def normalize_url_and_domain(raw_url: str) -> Tuple[str, Optional[str]]:
    trimmed = raw_url.rstrip(".,;:")
    parsed = urlparse(trimmed)
    host = (parsed.hostname or "").lower()
    if not host:
        return trimmed, None
    norm_url = f"{parsed.scheme.lower()}://{host}{parsed.path or ''}"
    if parsed.query:
        norm_url += f"?{parsed.query}"
    return norm_url, host


def normalize_amount(currency_raw: str, number_raw: str) -> str:
    cur_map = {
        "INR": "INR",
        "RS": "INR",
        "RS.": "INR",
        "₹": "INR",
        "USD": "USD",
        "$": "USD",
        "EUR": "EUR",
        "€": "EUR",
        "GBP": "GBP",
        "£": "GBP",
    }
    cur = cur_map.get(currency_raw.upper().strip(), currency_raw.upper().strip())
    num = float(number_raw.replace(",", ""))
    return f"{cur} {num:.2f}"


def _extract_from_segment(seg: TextSegment, nlp) -> List[ExtractedEntityCandidate]:
    text = seg.text
    loc = seg.source_location
    results: List[ExtractedEntityCandidate] = []

    # 1. URLs & derived DOMAINS (never fetched/opened)
    url_hosts = set()
    for m in URL_RE.finditer(text):
        raw_url = m.group(0).rstrip(".,;:")
        norm_url, domain = normalize_url_and_domain(raw_url)
        results.append(
            ExtractedEntityCandidate(
                entity_type="URL",
                raw_value=raw_url,
                normalized_value=norm_url,
                confidence=0.97,
                extraction_method="REGEX_URL",
                source_location=loc,
            )
        )
        if domain:
            url_hosts.add(domain)
            results.append(
                ExtractedEntityCandidate(
                    entity_type="DOMAIN",
                    raw_value=domain,
                    normalized_value=domain,
                    confidence=0.96,
                    extraction_method="URL_DOMAIN_DERIVATION",
                    source_location=loc,
                )
            )

    # 2. UPI references (check before emails so @exampleupi is classified as UPI_REFERENCE)
    upi_spans = []
    for m in UPI_RE.finditer(text):
        raw = m.group(0)
        upi_spans.append((m.start(), m.end()))
        results.append(
            ExtractedEntityCandidate(
                entity_type="UPI_REFERENCE",
                raw_value=raw,
                normalized_value=raw.lower(),
                confidence=0.95,
                extraction_method="REGEX_UPI",
                source_location=loc,
            )
        )

    # 3. Email addresses
    email_domains = set()
    for m in EMAIL_RE.finditer(text):
        if any(s <= m.start() < e for s, e in upi_spans):
            continue
        raw = m.group(0)
        results.append(
            ExtractedEntityCandidate(
                entity_type="EMAIL_ADDRESS",
                raw_value=raw,
                normalized_value=raw.lower(),
                confidence=0.96,
                extraction_method="REGEX_EMAIL",
                source_location=loc,
            )
        )
        email_domains.add(raw.split("@", 1)[1].lower())

    # 4. Standalone Domains (not already extracted from URLs or email domains unless explicit)
    for m in DOMAIN_RE.finditer(text):
        dom = m.group(0).lower()
        if dom not in url_hosts and dom not in email_domains:
            results.append(
                ExtractedEntityCandidate(
                    entity_type="DOMAIN",
                    raw_value=m.group(0),
                    normalized_value=dom,
                    confidence=0.86,
                    extraction_method="REGEX_DOMAIN",
                    source_location=loc,
                )
            )

    # 5. Transaction IDs
    txn_spans = []
    for m in TXN_RE.finditer(text):
        raw = m.group(0)
        txn_spans.append((m.start(), m.end()))
        results.append(
            ExtractedEntityCandidate(
                entity_type="TRANSACTION_ID",
                raw_value=raw,
                normalized_value=raw.upper(),
                confidence=0.95,
                extraction_method="REGEX_TXN_ID",
                source_location=loc,
            )
        )

    # 6. Account identifiers
    acct_spans = []
    for m in ACCOUNT_RE.finditer(text):
        raw = m.group(0)
        acct_spans.append((m.start(), m.end()))
        val = re.sub(r"\s+", "", m.group(1)).upper()
        results.append(
            ExtractedEntityCandidate(
                entity_type="ACCOUNT_IDENTIFIER",
                raw_value=raw,
                normalized_value=val,
                confidence=0.90,
                extraction_method="REGEX_ACCOUNT",
                source_location=loc,
            )
        )

    # 7. Amounts
    for m in AMOUNT_RE.finditer(text):
        raw = m.group(0)
        try:
            norm = normalize_amount(m.group(1), m.group(2))
            results.append(
                ExtractedEntityCandidate(
                    entity_type="AMOUNT",
                    raw_value=raw,
                    normalized_value=norm,
                    confidence=0.94,
                    extraction_method="REGEX_AMOUNT",
                    source_location=loc,
                )
            )
        except ValueError:
            pass

    # 8. Timestamps and Dates
    ts_spans = []
    for m in TIMESTAMP_RE.finditer(text):
        raw = m.group(0)
        ts_spans.append((m.start(), m.end()))
        results.append(
            ExtractedEntityCandidate(
                entity_type="TIMESTAMP",
                raw_value=raw,
                normalized_value=raw.strip(),
                confidence=0.92,
                extraction_method="REGEX_TIMESTAMP",
                source_location=loc,
            )
        )

    date_spans = []
    for m in DATE_RE.finditer(text):
        if any(s <= m.start() < e for s, e in ts_spans):
            continue
        raw = m.group(0)
        date_spans.append((m.start(), m.end()))
        parsed_date = parse_timestamp_string(raw.strip())
        norm_date = (
            parsed_date.normalized.strftime("%Y-%m-%d")
            if parsed_date.normalized is not None
            else raw.strip()
        )
        results.append(
            ExtractedEntityCandidate(
                entity_type="DATE",
                raw_value=raw,
                normalized_value=norm_date,
                confidence=0.88,
                extraction_method="REGEX_DATE",
                source_location=loc,
            )
        )

    # 8b. IPv4 addresses
    ip_spans = []
    for m in IP_RE.finditer(text):
        raw_ip = m.group(0)
        ip_spans.append((m.start(), m.end()))
        results.append(
            ExtractedEntityCandidate(
                entity_type="IP_ADDRESS",
                raw_value=raw_ip,
                normalized_value=raw_ip,
                confidence=0.92,
                extraction_method="REGEX_IP",
                source_location=loc,
            )
        )

    # 8c. Social media handles (avoid emails & UPI refs)
    all_at_spans = upi_spans + [(m.start(), m.end()) for m in EMAIL_RE.finditer(text)]
    for m in SOCIAL_HANDLE_RE.finditer(text):
        if any(s <= m.start() < e for s, e in all_at_spans):
            continue
        raw_handle = m.group(0)
        handle_norm = f"@{m.group(1).lower()}" if m.group(1) else raw_handle.lower()
        results.append(
            ExtractedEntityCandidate(
                entity_type="SOCIAL_HANDLE",
                raw_value=raw_handle,
                normalized_value=handle_norm,
                confidence=0.85,
                extraction_method="REGEX_SOCIAL_HANDLE",
                source_location=loc,
            )
        )

    # 9. Phone numbers (avoid matching inside timestamps, dates, txn IDs, IPs, or accounts)
    excluded_spans = ts_spans + date_spans + txn_spans + acct_spans + ip_spans
    for m in PHONE_RE.finditer(text):
        if any(s <= m.start() < e or s < m.end() <= e for s, e in excluded_spans):
            continue
        raw = m.group(0).strip()
        norm_phone = normalize_phone(raw)
        if norm_phone:
            results.append(
                ExtractedEntityCandidate(
                    entity_type="PHONE_NUMBER",
                    raw_value=raw,
                    normalized_value=norm_phone,
                    confidence=0.93,
                    extraction_method="REGEX_PHONE",
                    source_location=loc,
                )
            )

    # 10. Labeled Person / Organization (deterministic)
    for m in LABEL_PERSON_RE.finditer(text):
        name = m.group(1).strip(" .")
        if len(name) >= 3:
            results.append(
                ExtractedEntityCandidate(
                    entity_type="PERSON_NAME",
                    raw_value=name,
                    normalized_value=name,
                    confidence=0.82,
                    extraction_method="LABEL_RULE",
                    source_location=loc,
                    needs_review=True,
                )
            )

    for m in LABEL_ORG_RE.finditer(text):
        org = m.group(1).strip(" .")
        if len(org) >= 3:
            results.append(
                ExtractedEntityCandidate(
                    entity_type="ORGANIZATION",
                    raw_value=org,
                    normalized_value=org,
                    confidence=0.84,
                    extraction_method="LABEL_RULE",
                    source_location=loc,
                    needs_review=True,
                )
            )

    # 11. spaCy NER for PERSON and ORG (never auto-merged)
    if nlp is not None and len(text) <= 5000:
        doc = nlp(text)
        for ent in doc.ents:
            cleaned = ent.text.strip()
            if len(cleaned) < 3 or any(ch.isdigit() for ch in cleaned):
                continue
            if ent.label_ == "PERSON":
                results.append(
                    ExtractedEntityCandidate(
                        entity_type="PERSON_NAME",
                        raw_value=cleaned,
                        normalized_value=cleaned,
                        confidence=0.72,
                        extraction_method="SPACY_NER",
                        source_location=loc,
                        needs_review=True,
                    )
                )
            elif ent.label_ == "ORG":
                results.append(
                    ExtractedEntityCandidate(
                        entity_type="ORGANIZATION",
                        raw_value=cleaned,
                        normalized_value=cleaned,
                        confidence=0.74,
                        extraction_method="SPACY_NER",
                        source_location=loc,
                        needs_review=True,
                    )
                )

    return results


def extract_entities_from_output(output: ProcessorOutput) -> List[ExtractedEntityCandidate]:
    nlp = _load_spacy_nlp()
    segments = output.segments or (
        [TextSegment(text=output.full_text, source_location="document", method="FULL_TEXT")]
        if output.full_text
        else []
    )

    all_candidates: List[ExtractedEntityCandidate] = []
    seen_keys = set()

    for seg in segments:
        for cand in _extract_from_segment(seg, nlp):
            # Deduplicate identical (type, normalized, source_location) within same evidence
            dedup_key = (cand.entity_type, cand.normalized_value, cand.source_location)
            if dedup_key not in seen_keys:
                seen_keys.add(dedup_key)
                all_candidates.append(cand)

    return all_candidates
