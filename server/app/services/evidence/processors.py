from __future__ import annotations

import csv
import email
import email.policy
import io
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import pymupdf
from PIL import ExifTags, Image
import pytesseract

from app.core.config import get_settings


@dataclass
class TextSegment:
    text: str
    source_location: str
    method: str


@dataclass
class ProcessorOutput:
    full_text: str
    segments: List[TextSegment] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    raw_timestamps: List[Dict[str, Any]] = field(default_factory=list)
    partial_warnings: List[str] = field(default_factory=list)


def _run_tesseract_ocr(image: Image.Image) -> str:
    settings = get_settings()
    config_parts = ["--psm 6"]
    tessdata_dir = settings.local_tessdata_dir
    if tessdata_dir:
        config_parts.append(f'--tessdata-dir "{tessdata_dir}"')
    config = " ".join(config_parts)
    try:
        return pytesseract.image_to_string(image, lang="eng", config=config)
    except pytesseract.TesseractNotFoundError as exc:
        raise RuntimeError(
            "Tesseract OCR binary is not installed or not on PATH. "
            "Install Tesseract OCR to process image evidence."
        ) from exc
    except pytesseract.TesseractError as exc:
        raise RuntimeError(f"Tesseract OCR failed: {exc}") from exc


def process_image(raw_bytes: bytes) -> ProcessorOutput:
    image = Image.open(io.BytesIO(raw_bytes))
    metadata: Dict[str, Any] = {
        "width": image.width,
        "height": image.height,
        "mode": image.mode,
        "format": image.format,
    }

    raw_timestamps: List[Dict[str, Any]] = []
    try:
        exif = image.getexif()
        if exif:
            exif_data = {}
            for tag_id, value in exif.items():
                tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                exif_data[tag_name] = str(value)
            metadata["exif"] = exif_data
            for dt_key in ("DateTimeOriginal", "DateTimeDigitized", "DateTime"):
                if dt_key in exif_data and exif_data[dt_key].strip():
                    raw_timestamps.append(
                        {
                            "raw": exif_data[dt_key].strip(),
                            "source_location": f"exif:{dt_key}",
                            "method": "EXIF_METADATA",
                            "precision": "EXACT",
                        }
                    )
    except Exception:
        pass

    # Convert to RGB/grayscale for consistent OCR
    ocr_img = image.convert("RGB")
    text = _run_tesseract_ocr(ocr_img).strip()
    segments: List[TextSegment] = []
    for idx, line in enumerate(text.splitlines(), start=1):
        cleaned = line.strip()
        if cleaned:
            segments.append(
                TextSegment(text=cleaned, source_location=f"ocr:line {idx}", method="TESSERACT_OCR")
            )

    warnings: List[str] = []
    if not text:
        warnings.append("OCR completed but no readable text was detected in the image.")

    return ProcessorOutput(
        full_text=text,
        segments=segments,
        metadata=metadata,
        raw_timestamps=raw_timestamps,
        partial_warnings=warnings,
    )


def process_pdf(raw_bytes: bytes) -> ProcessorOutput:
    doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
    metadata: Dict[str, Any] = {
        "page_count": len(doc),
        "pdf_metadata": {k: str(v) for k, v in (doc.metadata or {}).items() if v},
    }
    raw_timestamps: List[Dict[str, Any]] = []
    for key in ("creationDate", "modDate"):
        val = (doc.metadata or {}).get(key)
        if val:
            raw_timestamps.append(
                {
                    "raw": str(val),
                    "source_location": f"pdf_metadata:{key}",
                    "method": "PDF_METADATA",
                    "precision": "EXACT",
                }
            )

    segments: List[TextSegment] = []
    page_texts: List[str] = []
    warnings: List[str] = []

    for page_idx in range(len(doc)):
        page = doc[page_idx]
        page_num = page_idx + 1
        embedded = (page.get_text("text") or "").strip()
        if len(embedded) >= 20:
            page_texts.append(embedded)
            segments.append(
                TextSegment(
                    text=embedded,
                    source_location=f"page {page_num}",
                    method="PYMUPDF_TEXT",
                )
            )
        else:
            # OCR fallback for scanned PDF pages
            try:
                pix = page.get_pixmap(dpi=200)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                ocr_text = _run_tesseract_ocr(img).strip()
                if ocr_text:
                    page_texts.append(ocr_text)
                    segments.append(
                        TextSegment(
                            text=ocr_text,
                            source_location=f"page {page_num} (OCR)",
                            method="PYMUPDF_OCR_FALLBACK",
                        )
                    )
                elif embedded:
                    page_texts.append(embedded)
                    segments.append(
                        TextSegment(
                            text=embedded,
                            source_location=f"page {page_num}",
                            method="PYMUPDF_TEXT",
                        )
                    )
            except Exception as exc:
                warnings.append(f"OCR fallback on page {page_num} failed: {exc}")
                if embedded:
                    page_texts.append(embedded)

    doc.close()
    return ProcessorOutput(
        full_text="\n\n".join(page_texts).strip(),
        segments=segments,
        metadata=metadata,
        raw_timestamps=raw_timestamps,
        partial_warnings=warnings,
    )


def process_txt(raw_bytes: bytes) -> ProcessorOutput:
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1")

    lines = text.splitlines()
    segments = [
        TextSegment(text=line.strip(), source_location=f"line {i}", method="TEXT_DECODE")
        for i, line in enumerate(lines, start=1)
        if line.strip()
    ]
    return ProcessorOutput(
        full_text=text.strip(),
        segments=segments,
        metadata={"line_count": len(lines), "char_count": len(text)},
    )


def _strip_html(html_text: str) -> str:
    clean = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html_text, flags=re.DOTALL | re.IGNORECASE)
    clean = re.sub(r"<[^>]+>", " ", clean)
    return re.sub(r"\s+", " ", clean).strip()


def process_eml(raw_bytes: bytes) -> ProcessorOutput:
    msg = email.parser.BytesParser(policy=email.policy.default).parsebytes(raw_bytes)
    headers = {
        "from": str(msg.get("From", "") or ""),
        "to": str(msg.get("To", "") or ""),
        "subject": str(msg.get("Subject", "") or ""),
        "date": str(msg.get("Date", "") or ""),
        "message_id": str(msg.get("Message-ID", "") or ""),
        "reply_to": str(msg.get("Reply-To", "") or ""),
        "authentication_results": str(msg.get("Authentication-Results", "") or ""),
        "received_count": len(msg.get_all("Received", []) or []),
    }

    segments: List[TextSegment] = []
    for k in ("from", "to", "subject", "date", "reply_to"):
        if headers[k]:
            segments.append(
                TextSegment(
                    text=f"{k.upper()}: {headers[k]}",
                    source_location=f"header:{k}",
                    method="EMAIL_HEADER_PARSER",
                )
            )

    raw_timestamps: List[Dict[str, Any]] = []
    if headers["date"]:
        raw_timestamps.append(
            {
                "raw": headers["date"],
                "source_location": "header:Date",
                "method": "EMAIL_HEADER_DATE",
                "precision": "EXACT",
            }
        )

    body_parts: List[str] = []
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = str(part.get_content_disposition() or "")
            if disp == "attachment":
                continue
            if ctype == "text/plain":
                content = part.get_content()
                if isinstance(content, str) and content.strip():
                    body_parts.append(content.strip())
            elif ctype == "text/html" and not body_parts:
                content = part.get_content()
                if isinstance(content, str) and content.strip():
                    body_parts.append(_strip_html(content))
    else:
        content = msg.get_content()
        if isinstance(content, str):
            if msg.get_content_type() == "text/html":
                body_parts.append(_strip_html(content))
            else:
                body_parts.append(content.strip())

    body_text = "\n".join(body_parts).strip()
    if body_text:
        for idx, line in enumerate(body_text.splitlines(), start=1):
            if line.strip():
                segments.append(
                    TextSegment(
                        text=line.strip(),
                        source_location=f"body:line {idx}",
                        method="EMAIL_BODY_PARSER",
                    )
                )

    combined = "\n".join(
        [
            f"From: {headers['from']}",
            f"To: {headers['to']}",
            f"Subject: {headers['subject']}",
            f"Date: {headers['date']}",
            "",
            body_text,
        ]
    ).strip()

    return ProcessorOutput(
        full_text=combined,
        segments=segments,
        metadata={"email_headers": headers},
        raw_timestamps=raw_timestamps,
    )


def process_csv(raw_bytes: bytes) -> ProcessorOutput:
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1")

    reader = csv.DictReader(io.StringIO(text))
    fieldnames = reader.fieldnames or []
    rows: List[Dict[str, str]] = []
    segments: List[TextSegment] = []

    for row_idx, row in enumerate(reader, start=1):
        clean_row = {str(k): (v or "").strip() for k, v in row.items() if k is not None}
        rows.append(clean_row)
        row_summary = " | ".join(f"{k}: {v}" for k, v in clean_row.items() if v)
        if row_summary:
            segments.append(
                TextSegment(
                    text=row_summary,
                    source_location=f"row {row_idx}",
                    method="CSV_ROW_PARSER",
                )
            )

    formatted_lines = [", ".join(fieldnames)] + [
        " | ".join(f"{k}={v}" for k, v in r.items()) for r in rows
    ]

    return ProcessorOutput(
        full_text="\n".join(formatted_lines).strip(),
        segments=segments,
        metadata={"columns": fieldnames, "row_count": len(rows), "sample_rows": rows[:20]},
    )


def run_processor(file_format: str, raw_bytes: bytes) -> ProcessorOutput:
    fmt = file_format.upper()
    if fmt in {"PNG", "JPG", "JPEG"}:
        return process_image(raw_bytes)
    if fmt == "PDF":
        return process_pdf(raw_bytes)
    if fmt == "TXT":
        return process_txt(raw_bytes)
    if fmt == "EML":
        return process_eml(raw_bytes)
    if fmt == "CSV":
        return process_csv(raw_bytes)
    raise ValueError(f"Unsupported evidence format: {file_format}")
