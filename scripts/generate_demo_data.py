from __future__ import annotations

import io
from pathlib import Path
from typing import Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def _get_font(size: int = 22):
    candidates = [
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _render_text_card_png(header: str, lines: List[str], footer: str = "") -> bytes:
    img = Image.new("RGB", (1100, 560), color=(248, 250, 252))
    draw = ImageDraw.Draw(img)
    title_font = _get_font(26)
    body_font = _get_font(22)
    small_font = _get_font(18)

    # Top bar
    draw.rectangle([0, 0, 1100, 74], fill=(15, 41, 66))
    draw.text((32, 22), header, fill=(255, 255, 255), font=title_font)

    # Message card
    draw.rounded_rectangle([32, 102, 1068, 480], radius=12, fill=(255, 255, 255), outline=(203, 213, 225), width=2)
    y = 132
    for line in lines:
        draw.text((56, y), line, fill=(15, 23, 42), font=body_font)
        y += 42

    if footer:
        draw.text((32, 508), footer, fill=(71, 85, 105), font=small_font)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _render_payment_receipt_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle("DEMO ONLY - Payment Receipt TXN-MB-20261118-88421")
    c.setAuthor("ECHO Synthetic Demo Generator")

    c.setFont("Helvetica-Bold", 16)
    c.drawString(56, 780, "DEMO ONLY - SIMULATED PAYMENT RECEIPT")
    c.setFont("Helvetica", 11)
    lines = [
        "Notice: Fictional demonstration artifact. Not a real financial record.",
        "",
        "Platform: Meridian Demo Bank Mobile Transfer",
        "Transaction ID: TXN-MB-20261118-88421",
        "Amount: INR 48,500.00",
        "Timestamp: 2026-11-18 14:32:00 IST",
        "Beneficiary Name: DEMO Escrow Desk",
        "Beneficiary Account: A/C 9910004421",
        "UPI Reference: demo.escrow99@exampleupi",
        "Organization: Meridian Demo Bank",
        "Remarks: KYC Verification Fee (DEMO ONLY)",
    ]
    y = 740
    for line in lines:
        c.drawString(56, y, line)
        y -= 22

    c.showPage()
    c.save()
    return buf.getvalue()


def build_demo_evidence_files() -> List[Tuple[str, str, bytes]]:
    """
    Return the 6 reproducible synthetic DEMO ONLY evidence artifacts:
    [(filename, mime_type, raw_bytes), ...]
    """
    file1_png = _render_text_card_png(
        header="DEMO ONLY - WhatsApp Chat Screenshot",
        lines=[
            "Sender: +91 98201-44510 (Meridian Demo Support)",
            "Message: Dear Customer, your account KYC expires today.",
            "Complete verification immediately at:",
            "https://secure-meridianbank-verify.example.com/kyc",
            "Do not share OTP. Contact +91 98201-44510 for help.",
            "Timestamp: 2026-11-18 14:12 IST",
        ],
        footer="DEMO ONLY synthetic artifact for ECHO reconstruction testing.",
    )

    file2_txt = (
        "DEMO ONLY - SUSPICIOUS WEBSITE RECORD (NOT VISITED BY ECHO)\n"
        "Recorded URL: https://secure-meridianbank-verify.example.com/kyc\n"
        "Derived Domain: secure-meridianbank-verify.example.com\n"
        "Page Reference: Fake KYC Verification Form (Meridian Demo Bank)\n"
        "Observed Timestamp: 2026-11-18 14:18:00 IST\n"
        "Note: Victim reported copying this URL from WhatsApp message before opening.\n"
    ).encode("utf-8")

    file3_csv = (
        "record_type,caller_number,caller_label,call_timestamp,duration_seconds,notes\n"
        "DEMO_CALL_LOG,+919820144510,DEMO Meridian Support Desk,2026-11-18 14:25:00 IST,412,"
        "Caller requested verification fee transfer (DEMO ONLY)\n"
    ).encode("utf-8")

    file4_pdf = _render_payment_receipt_pdf()

    file5_eml = (
        "From: alerts@meridian-demo-bank.example\r\n"
        "To: demo.victim@example.com\r\n"
        "Subject: [DEMO ONLY] Debit Alert for TXN-MB-20261118-88421\r\n"
        "Date: Wed, 18 Nov 2026 15:18:00 +0530\r\n"
        "Message-ID: <demo-alert-88421@meridian-demo-bank.example>\r\n"
        "Authentication-Results: spf=pass (demo simulation)\r\n"
        "Content-Type: text/plain; charset=utf-8\r\n\r\n"
        "DEMO ONLY - SIMULATED BANK EMAIL NOTIFICATION\r\n"
        "Dear Customer,\r\n"
        "A debit of INR 48,500.00 occurred under Transaction ID: TXN-MB-20261118-88421.\r\n"
        "Beneficiary UPI: demo.escrow99@exampleupi\r\n"
        "Recorded Notification Time: 2026-11-18 15:18:00 IST\r\n"
        "Note: Timestamp intentionally differs by 46 minutes from receipt for conflict testing.\r\n"
    ).encode("utf-8")

    file6_png = _render_text_card_png(
        header="DEMO ONLY - Follow-up SMS Screenshot",
        lines=[
            "Sender: +91 98201 44510",
            "Text: Your reference 88421 is pending confirmation.",
            "Reply or call +91 98201 44510 to release hold.",
            "Status: Timestamp cropped/missing from screenshot",
        ],
        footer="DEMO ONLY synthetic artifact with deliberate missing timestamp & partial ref 88421.",
    )

    return [
        ("01_whatsapp_impersonation_screenshot.png", "image/png", file1_png),
        ("02_suspicious_website_record.txt", "text/plain", file2_txt),
        ("03_fake_support_call_record.csv", "text/csv", file3_csv),
        ("04_payment_receipt_demo.pdf", "application/pdf", file4_pdf),
        ("05_bank_alert_email.eml", "message/rfc822", file5_eml),
        ("06_followup_sms_screenshot.png", "image/png", file6_png),
    ]


def write_demo_files_to_dir(output_dir: Path) -> Dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    written: Dict[str, Path] = {}
    for fname, _mime, data in build_demo_evidence_files():
        p = output_dir / fname
        p.write_bytes(data)
        written[fname] = p
    return written


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "demo_output"
    files = write_demo_files_to_dir(out)
    for name, path in files.items():
        print(f"Generated DEMO ONLY file: {name} -> {path} ({path.stat().st_size} bytes)")
