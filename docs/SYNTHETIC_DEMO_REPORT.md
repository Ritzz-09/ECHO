# ECHO — Synthetic Demonstration Scenario Report

> **Disclaimer:** Every name, phone number, email address, domain, UPI reference, account identifier, and transaction record in this demonstration scenario is **100% synthetic (`DEMO ONLY`)**. No real victim, bank, or third-party data is used. Reserved `.example` / `.example.com` domains are used throughout, and ECHO never visits or executes recorded URLs.

---

## 1. Scenario Overview

- **Incident Title:** `Online Banking Impersonation Fraud`
- **Category:** `Online financial fraud`
- **Incident Date:** `2026-11-18`
- **Purpose:** Demonstrate ECHO's complete end-to-end forensic workflow — multi-format ingestion, OCR/NLP extraction, entity normalization, `AES-256-GCM` vaulting, `SHA-256` integrity checking, NetworkX relationship discovery, timeline reconstruction, contradiction detection, source-grounded Q&A, evidence-gap scoring, and PDF/JSON reporting.

---

## 2. Synthetic Evidence Artifacts (6 Files)

Generated reproducibly by [`server/app/services/demo_generator.py`](../server/app/services/demo_generator.py) (and [`scripts/generate_demo_data.py`](../scripts/generate_demo_data.py)):

| # | Filename | Format | Processing Method | Key Extracted Entities & Purpose |
|---|---|---|---|---|
| **01** | `01_whatsapp_impersonation_screenshot.png` | PNG (`image/png`) | **Tesseract OCR** + Regex + spaCy | Phone `+91 98201-44510`, phishing URL `https://secure-meridianbank-verify.example.com/kyc`, timestamp `2026-11-18 14:12 IST` |
| **02** | `02_suspicious_website_record.txt` | TXT (`text/plain`) | UTF-8 text + URL/domain parser | Matching URL & derived domain `secure-meridianbank-verify.example.com`, timestamp `2026-11-18 14:18:00 IST` (never fetched) |
| **03** | `03_fake_support_call_record.csv` | CSV (`text/csv`) | `csv.DictReader` row parser | Normalized phone `+919820144510`, call duration `412s`, timestamp `2026-11-18 14:25:00 IST` |
| **04** | `04_payment_receipt_demo.pdf` | PDF (`application/pdf`) | **PyMuPDF** text extraction | Transaction ID `TXN-MB-20261118-88421`, amount `INR 48,500.00`, beneficiary `DEMO Escrow Desk` (`A/C 9910004421`), UPI `demo.escrow99@exampleupi`, timestamp `2026-11-18 14:32:00 IST` |
| **05** | `05_bank_alert_email.eml` | EML (`message/rfc822`) | Python `email` header & body parser | Sender `alerts@meridian-demo-bank.example`, matching `TXN-MB-20261118-88421`, `INR 48,500.00`, `demo.escrow99@exampleupi`, timestamp `2026-11-18 15:18:00 IST` (**46-min conflict**) |
| **06** | `06_followup_sms_screenshot.png` | PNG (`image/png`) | **Tesseract OCR** + Regex | Phone `+91 98201 44510`, partial ref `88421`, **deliberate missing timestamp** (cropped screenshot) |

---

## 3. Forensic Capabilities Demonstrated

### A. Entity Extraction & Normalization
- **Phone Normalization:** Three formatting variants (`+91 98201-44510`, `+919820144510`, `+91 98201 44510`) normalize deterministically to `+919820144510`, linking Artifacts `01`, `03`, and `06`.
- **Safe URL/Domain Handling:** Extracts `https://secure-meridianbank-verify.example.com/kyc` and `secure-meridianbank-verify.example.com` across Artifacts `01` and `02` without making any outbound network request.
- **Exact Financial Matching:** Links Artifacts `04` and `05` via `TXN-MB-20261118-88421` and `demo.escrow99@exampleupi`.

### B. Explainable Evidence Continuity Graph (NetworkX + Cytoscape.js)
- Automatically builds `EVIDENCE`, `ENTITY`, and `EVENT` nodes and proposes cross-artifact relationships with human-readable explanations (e.g., exact normalized phone number or transaction reference match).
- **Zero Auto-Verification:** All system-discovered links start as `AI_SUGGESTED` or `UNCERTAIN` (`verified = 0`) until explicitly approved, rejected, or undone by the user.

### C. Contradiction & Chronology Intelligence (Deliberate Edge Cases)
1. **Timestamp Conflict (`46 minutes`):** `04_payment_receipt_demo.pdf` records `14:32:00 IST` while `05_bank_alert_email.eml` records `15:18:00 IST` for `TXN-MB-20261118-88421`. Both timestamps remain visible side-by-side in the **Timeline** and **Contradiction Centre** rather than silently picking one.
2. **Missing Timestamp:** `06_followup_sms_screenshot.png` intentionally omits a timestamp and stays classified as `MISSING` (file upload time is never substituted).

### D. Cryptographic Integrity & Tamper Detection
- Computes `SHA-256` over exact uploaded bytes before encrypting originals at rest with `AES-256-GCM`.
- Includes a one-click **Simulate Tamper Copy** check on `04_payment_receipt_demo.pdf`, demonstrating `MISMATCH` detection on a modified copy while keeping the preserved original `MATCH` intact.

### E. Source-Grounded Investigation Assistant & Gap Intelligence
- **Evidence Gap Intelligence:** Evaluates the incident against the `ONLINE_BANKING_IMPERSONATION` profile, computing a deterministic completeness score and highlighting unresolved conflicts and unverified links.
- **Investigation Assistant:** Answers natural-language queries (e.g., *"Which evidence contains `+91 98201-44510`?"*, *"Are there any conflicting timestamps?"*) with clickable `[E001]` source references and refuses unsupported claims.
- **Exports:** Generates downloadable **PDF** (ReportLab) and structured **JSON** incident reconstruction reports with source provenance and explicit technical/legal disclaimers.

---

## 4. How to Run the Synthetic Demo

- **Live Public Deployment:** Open **https://echo-platform-seven.vercel.app** and click **1-Click Jury Demo (Isolated Sandbox)** on the login screen (creates an isolated sandbox account and seeds all 6 artifacts automatically), or register an account and click **Load Demo Scenario** on the Dashboard.
- **Local Script:** Run `python scripts/generate_demo_data.py` to write the 6 sample files into `scripts/demo_output/` for manual drag-and-drop upload testing.
