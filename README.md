# ECHO — Evidence Continuity & Holistic Online-Abuse Support

**Evidence Continuity Graph – An Intelligent Cybercrime Evidence Reconstruction and Integrity Platform**

> **FROM FRAGMENTED DIGITAL EVIDENCE TO ONE CONNECTED INCIDENT HISTORY.**

**Live Deployment (Vercel + Neon Postgres):**
- **App URL:** https://echo-platform-seven.vercel.app
- **Alternate Alias:** https://echo-platform-ritzz-09s-projects.vercel.app
- **API Health Check:** https://echo-platform-seven.vercel.app/api/health

ECHO transforms fragmented cybercrime artifacts—chat screenshots, suspicious URLs, call logs, PDF payment receipts, and email notifications—into a unified, source-traceable, chronological, and integrity-verified incident history while keeping the victim in full control.

---

## Table of Contents

1. [Core Principles](#core-principles)
2. [Key Capabilities](#key-capabilities)
3. [Technology Stack](#technology-stack)
4. [Project Structure](#project-structure)
5. [Quick Start (Docker + Windows / Linux)](#quick-start)
6. [Synthetic Demonstration Scenario (`DEMO ONLY`)](#synthetic-demonstration-scenario)
7. [Testing](#testing)
8. [Documentation & Legal Disclaimer](#documentation--legal-disclaimer)

---

## Core Principles

ECHO is designed around strict forensic honesty and victim-controlled privacy:

- **Source Traceability:** Every extracted entity references its source evidence (`evidence_id` and `source_location`).
- **Explainable Graph Links:** Every proposed relationship includes a clear human-readable explanation and generation method.
- **Human-in-the-Loop Verification:** AI/system-suggested relationships (`AI_SUGGESTED`, `UNCERTAIN`) **never** become `VERIFIED` facts automatically; users explicitly approve, reject, or manually link nodes (`USER_LINKED`).
- **Timestamp Integrity:** Missing timestamps remain `MISSING` (file upload time is never substituted). Conflicting timestamps are displayed side-by-side with their source files.
- **Cryptographic Verification Boundaries:** `SHA-256` verifies whether a stored file matches its fingerprint recorded at upload—it does **not** prove pre-upload authenticity.
- **Encrypted Storage & Safe Handling:** Original uploaded files are preserved encrypted at rest (`AES-256-GCM`) outside public web directories. Uploaded files are never executed, suspicious URLs are never visited or fetched, and evidence is never auto-shared with third parties or authorities.
- **No Legal Certification Claims:** Generated PDF/JSON reports are structured organizational aids, not legally certified or automatically court-admissible documents.

---

## Key Capabilities

1. **Encrypted Evidence Vault & Multi-Format Processing**
   - Supports **PNG, JPG/JPEG, PDF, TXT, EML, CSV** with extension, MIME, size-limit, path-traversal, and magic-byte validation.
   - Computes `SHA-256` over exact original bytes prior to `AES-256-GCM` encryption.
   - Extracts text via **Tesseract OCR** (images + scanned PDF fallback), **PyMuPDF** (PDF text & metadata), Python `email` parser (EML headers & body), and `csv.DictReader`.
2. **Entity Extraction & Normalization**
   - Extracts and normalizes 14 entity types (`PHONE_NUMBER`, `EMAIL_ADDRESS`, `URL`, `DOMAIN`, `TRANSACTION_ID`, `UPI_REFERENCE`, `ACCOUNT_IDENTIFIER`, `AMOUNT`, `DATE`, `TIMESTAMP`, `PERSON_NAME`, `ORGANIZATION`, `IP_ADDRESS`, `SOCIAL_HANDLE`) via deterministic rules and **spaCy** NER.
3. **Evidence Continuity Graph (NetworkX + Cytoscape.js)**
   - Constructs a relational graph of `EVIDENCE`, `ENTITY`, and `EVENT` nodes with contradiction indicators.
   - Hybrid **Exact**, **Normalized**, **Fuzzy** (RapidFuzz), and **Contextual** matching with confidence scoring, Undo support, and `VERIFIED`, `USER_LINKED`, `AI_SUGGESTED`, `UNCERTAIN`, `CONFLICTING`, and `REJECTED` statuses.
4. **Evidence Contradiction & Inconsistency Detection Engine**
   - Modular analyzers (`timestamp_analyzer`, `entity_analyzer`, `transaction_analyzer`, `url_analyzer`, `duplicate_analyzer`, `chronology_analyzer`) detecting `HIGH`/`MEDIUM`/`LOW` conflicts across timestamps, amounts, entities, URLs/domains, SHA-256/perceptual duplicates, and event ordering.
   - Side-by-side Contradiction Centre preserving original extracted values and resolution history.
5. **ECHO Investigation Assistant**
   - Source-grounded, incident-scoped natural-language assistant backed by 9 structured forensic tools (`search_evidence`, `search_entities`, `get_evidence_details`, `get_relationships`, `get_incident_timeline`, `get_integrity_status`, `get_contradictions`, `get_evidence_gaps`, `generate_incident_summary`).
   - Answers include clickable `[E001]` source cards, fact-vs-interpretation separation, prompt-injection defense, and refusal when evidence cannot support a claim.
6. **Incident Timeline Reconstruction**
   - Reconstructs chronological events from evidence content, email headers, EXIF/PDF metadata, and user-entered dates with precision labels (`EXACT`, `APPROXIMATE`, `DATE_ONLY`, `MISSING`, `CONFLICTING`).
7. **Evidence Gap Intelligence**
   - Evaluates the `ONLINE_BANKING_IMPERSONATION` profile across 10 structured requirements (`AVAILABLE`, `MISSING`, `CONFLICTED`, `UNVERIFIED`, `NOT_APPLICABLE`, `NEEDS_REVIEW`) with a transparent completeness score formula and cautious next-step recommendations.
8. **AI-Assisted Incident Summary (Optional LLM)**
   - Strictly separates **Extracted Information**, **User-Provided Information**, **System-Generated Interpretation**, and **Unresolved Information**.
   - Runs fully deterministically without external API keys; optionally refines wording when `ECHO_LLM_API_KEY` is provided without fabricating facts.
9. **PDF & JSON Reporting + Hash-Linked Audit Trail**
   - Generates comprehensive **ReportLab PDF** and structured **JSON** exports on explicit user request (including contradictions and resolution history), backed by an append-only hash-linked `audit_logs` sequence.

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Cytoscape.js, Recharts, Lucide React, Axios, React Router, Vitest |
| **Backend** | Python, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic |
| **Database** | PostgreSQL 16 (via Docker Compose; SQLite supported for zero-dependency local dev/testing) |
| **Forensics & NLP** | `hashlib` (SHA-256), `cryptography` (AES-256-GCM), `pytesseract` + Tesseract OCR, PyMuPDF, `email`, `csv`, NetworkX, RapidFuzz, spaCy (`en_core_web_sm`), ReportLab |

---

## Project Structure

```text
ECHO/
├── client/                     # React + TypeScript + Vite + Tailwind frontend
│   └── src/
│       ├── components/         # Reusable badges & 9 Incident Workspace tabs (incl. Contradiction Centre & Assistant)
│       ├── context/            # AuthContext (JWT session state)
│       ├── layouts/            # Persistent sidebar & active-incident top bar
│       ├── pages/              # Auth, Dashboard, Incidents, Create, Workspace, Audit, Settings
│       ├── services/           # Typed Axios API modules
│       ├── test/               # Vitest + React Testing Library suite (9 tests)
│       └── types/              # TypeScript interfaces
├── server/                     # FastAPI backend
│   ├── app/
│   │   ├── api/                # Organized FastAPI routers (auth, incidents, evidence, graph, timeline, contradictions, assistant, intelligence, gaps, summary, reports, audit, demo, dashboard)
│   │   ├── core/               # Settings, scrypt hashing, JWT, AES-256-GCM, SHA-256
│   │   ├── database/           # SQLAlchemy Base & session management
│   │   ├── models/             # 14 normalized relational tables
│   │   ├── schemas/            # Pydantic request/response contracts
│   │   └── services/           # Modular evidence, extraction, integrity, graph, contradiction_engine, assistant, timeline, gaps, reports & AI services
│   ├── migrations/             # Alembic configuration and schema migrations (0001, 0002)
│   ├── storage/                # Encrypted vault & report export directories (gitignored)
│   └── tests/                  # Pytest unit, security & end-to-end persistence tests (11 tests)
├── scripts/
│   ├── generate_demo_data.py   # Reproducible 6-artifact DEMO ONLY generator
│   ├── seed_demo.py            # CLI seeder for demo user & incident
│   └── reset_demo.py           # CLI reset script for repeatable demos
├── docs/
│   ├── ARCHITECTURE.md
│   ├── API.md
│   ├── SECURITY.md
│   └── DEMO_GUIDE.md
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Quick Start

### Prerequisites
- **Python 3.11+**
- **Node.js 20+ & npm** (or **Deno 2.9+** with `deno task`)
- **PostgreSQL 16+** or **Docker Desktop** (for `docker-compose.yml`)
- **Tesseract OCR** (`choco install tesseract` / UB Mannheim installer on Windows; `apt install tesseract-ocr` / `pacman -S tesseract` on Linux)

### 1. Start PostgreSQL (Docker Compose)
```powershell
docker compose up -d postgres
```

### 2. Configure Environment
```powershell
Copy-Item .env.example .env
# Edit .env and replace ECHO_JWT_SECRET and ECHO_ENCRYPTION_KEY with strong random values
```

### 3. Backend Setup & Migrations
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r server\requirements.txt
python -m spacy download en_core_web_sm

cd server
alembic upgrade head
```

### 4. Start Backend & Frontend
Terminal 1 (Backend on `http://127.0.0.1:8000`):
```powershell
cd server
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2 (Frontend on `http://localhost:5173`):
```powershell
cd client
npm install
npm run dev
```
> **Note (Deno alternative):** If Node.js is not installed, run `deno install --node-modules-dir` and `deno task dev` inside `client/`.

---

## Synthetic Demonstration Scenario

ECHO ships with a reproducible **`DEMO ONLY`** scenario (*Online Banking Impersonation Fraud*) containing 6 fictional multi-format artifacts, repeated identifiers (`+91 98201-44510`, `TXN-MB-20261118-88421`), an intentional **46-minute timestamp conflict** between the PDF receipt and EML alert, and a **missing timestamp** SMS screenshot:

```powershell
# Generate raw synthetic files under scripts/demo_output/
python scripts\generate_demo_data.py

# Or seed directly into the database (demo.user@echo.local / DemoEcho2026!)
python scripts\seed_demo.py
```

You can also click **Load Demo Scenario** directly from the Dashboard UI after registering or logging in, and use **Test Mismatch on Separate Copy** in the Evidence Integrity Panel to verify SHA-256 tampering detection without touching the preserved encrypted original.

---

## Testing

```powershell
# Backend unit, security, and end-to-end persistence tests
cd server
pytest -v

# Frontend Vitest component & workflow tests
cd client
npm test
```

---

## Documentation & Legal Disclaimer

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Synthetic Demo Report](docs/SYNTHETIC_DEMO_REPORT.md)
- [API Reference](docs/API.md)
- [Security & Privacy Model](docs/SECURITY.md)
- [Demonstration Walkthrough](docs/DEMO_GUIDE.md)

> **Disclaimer:** ECHO is a prototype digital evidence organization and reconstruction platform. Matching SHA-256 digests confirm only that stored files match their upload-time fingerprints; they do not establish pre-upload authenticity, and generated reports are not legally certified or automatically admissible in court.
