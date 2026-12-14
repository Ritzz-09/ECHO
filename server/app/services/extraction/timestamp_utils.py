from __future__ import annotations

import email.utils
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

IST_TZ = timezone(timedelta(hours=5, minutes=30), name="IST")

TZ_MAP = {
    "UTC": timezone.utc,
    "GMT": timezone.utc,
    "Z": timezone.utc,
    "IST": IST_TZ,
    "EST": timezone(timedelta(hours=-5), name="EST"),
    "PST": timezone(timedelta(hours=-8), name="PST"),
}


@dataclass
class ParsedTimestamp:
    raw: str
    normalized: Optional[datetime]
    timezone_str: Optional[str]
    precision: str  # EXACT, APPROXIMATE, DATE_ONLY, MISSING
    confidence: float


def parse_timestamp_string(raw: str) -> ParsedTimestamp:
    text = raw.strip()
    if not text:
        return ParsedTimestamp(raw=raw, normalized=None, timezone_str=None, precision="MISSING", confidence=0.0)

    # 1. PDF metadata format: D:20261118143200+05'30' or D:20261118143200Z
    pdf_match = re.match(
        r"^D:(\d{4})(\d{2})(\d{2})(\d{2})?(\d{2})?(\d{2})?([Zz]|[+-]\d{2}'?\d{2}'?)?$",
        text,
    )
    if pdf_match:
        y, mo, d = int(pdf_match.group(1)), int(pdf_match.group(2)), int(pdf_match.group(3))
        h = int(pdf_match.group(4) or 0)
        mi = int(pdf_match.group(5) or 0)
        s = int(pdf_match.group(6) or 0)
        tz_raw = (pdf_match.group(7) or "").replace("'", "")
        tz = timezone.utc
        tz_label = "UTC"
        if tz_raw and tz_raw.upper() != "Z":
            sign = 1 if tz_raw[0] == "+" else -1
            oh, om = int(tz_raw[1:3]), int(tz_raw[3:5])
            tz = timezone(sign * timedelta(hours=oh, minutes=om))
            tz_label = tz_raw
        try:
            dt = datetime(y, mo, d, h, mi, s, tzinfo=tz)
            return ParsedTimestamp(raw=text, normalized=dt, timezone_str=tz_label, precision="EXACT", confidence=0.95)
        except ValueError:
            pass

    # 2. RFC 2822 email Date header
    try:
        dt = email.utils.parsedate_to_datetime(text)
        if dt is not None:
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
                tz_label = "UNSPECIFIED(UTC)"
            else:
                tz_label = dt.tzname() or str(dt.utcoffset())
            return ParsedTimestamp(raw=text, normalized=dt, timezone_str=tz_label, precision="EXACT", confidence=0.97)
    except Exception:
        pass

    # 3. EXIF timestamp YYYY:MM:DD HH:MM:SS
    exif_match = re.match(r"^(\d{4}):(\d{2}):(\d{2})\s+(\d{2}):(\d{2}):(\d{2})$", text)
    if exif_match:
        try:
            dt = datetime(
                int(exif_match.group(1)),
                int(exif_match.group(2)),
                int(exif_match.group(3)),
                int(exif_match.group(4)),
                int(exif_match.group(5)),
                int(exif_match.group(6)),
                tzinfo=timezone.utc,
            )
            return ParsedTimestamp(raw=text, normalized=dt, timezone_str="EXIF_LOCAL", precision="EXACT", confidence=0.85)
        except ValueError:
            pass

    # 4. ISO / standard datetime with optional TZ label (e.g. 2026-11-18 14:32:00 IST or 2026-11-18 14:12 IST)
    tz_label: Optional[str] = None
    tz_obj: timezone = timezone.utc
    cleaned = text
    tz_suffix = re.search(r"\b(UTC|GMT|IST|EST|PST|Z)\b$", cleaned, re.IGNORECASE)
    if tz_suffix:
        tz_label = tz_suffix.group(1).upper()
        tz_obj = TZ_MAP.get(tz_label, timezone.utc)
        cleaned = cleaned[: tz_suffix.start()].strip()
    else:
        offset_suffix = re.search(r"([+-]\d{2}:?\d{2})$", cleaned)
        if offset_suffix:
            off_str = offset_suffix.group(1).replace(":", "")
            sign = 1 if off_str[0] == "+" else -1
            oh, om = int(off_str[1:3]), int(off_str[3:5])
            tz_obj = timezone(sign * timedelta(hours=oh, minutes=om))
            tz_label = offset_suffix.group(1)
            cleaned = cleaned[: offset_suffix.start()].strip()

    cleaned_iso = cleaned.replace("T", " ")
    datetime_formats = [
        ("%Y-%m-%d %H:%M:%S", "EXACT", 0.96),
        ("%Y-%m-%d %H:%M", "EXACT", 0.93),
        ("%d-%m-%Y %H:%M:%S", "EXACT", 0.92),
        ("%d-%m-%Y %H:%M", "EXACT", 0.90),
        ("%d/%m/%Y %H:%M:%S", "EXACT", 0.92),
        ("%d/%m/%Y %H:%M", "EXACT", 0.90),
        ("%d %b %Y %H:%M:%S", "EXACT", 0.92),
        ("%d %b %Y %H:%M", "EXACT", 0.90),
        ("%Y-%m-%d", "DATE_ONLY", 0.85),
        ("%d-%m-%Y", "DATE_ONLY", 0.82),
        ("%d/%m/%Y", "DATE_ONLY", 0.82),
        ("%d %b %Y", "DATE_ONLY", 0.82),
        ("%d %B %Y", "DATE_ONLY", 0.82),
    ]
    for fmt, prec, conf in datetime_formats:
        try:
            dt = datetime.strptime(cleaned_iso, fmt)
            dt = dt.replace(tzinfo=tz_obj)
            return ParsedTimestamp(
                raw=text,
                normalized=dt,
                timezone_str=tz_label or "UNSPECIFIED",
                precision=prec,
                confidence=conf,
            )
        except ValueError:
            continue

    # 5. Approximate phrases
    if re.search(r"\b(around|approx|about|nearly|morning|afternoon|evening)\b", text, re.IGNORECASE):
        return ParsedTimestamp(
            raw=text,
            normalized=None,
            timezone_str=tz_label,
            precision="APPROXIMATE",
            confidence=0.5,
        )

    return ParsedTimestamp(raw=text, normalized=None, timezone_str=None, precision="MISSING", confidence=0.0)
