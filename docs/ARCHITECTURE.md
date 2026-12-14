# ECHO Architecture

## High-Level Layers

1. **Client Layer (`client/`)**
   - React + TypeScript SPA styled with deep navy / dark blue panels and cyan/emerald semantic accents.
   - `AppLayout` provides persistent 9-item navigation and an active-incident context bar.
   - `Cytoscape.js` renders interactive Evidence, Entity, and Event nodes with edge styles mapped to `VERIFIED`, `USER_LINKED`, `AI_SUGGESTED`, and `UNCERTAIN`.
   - `Recharts` displays live database aggregations on `/dashboard`.

2. **API & Authorization Layer (`server/app/api/`)**
   - FastAPI routers separated by domain (`auth`, `dashboard`, `incidents`, `evidence`, `graph`, `timeline`, `contradictions`, `assistant`, `intelligence`, `gaps`, `summary`, `reports`, `audit`, `demo`).
   - Every resource route validates JWT identity and verifies `incident.user_id == current_user.id` via `deps.py`.

3. **Forensic Processing & Intelligence Services (`server/app/services/`)**
   - **Validator (`evidence/validator.py`)**: Enforces extension allowlist, MIME match, file size limit, path-traversal rejection, and magic-byte/text-structure checks.
   - **Encrypted Vault & Integrity (`integrity/vault_service.py`)**: Computes SHA-256 of original bytes before encrypting with AES-256-GCM (`storage/vault/<uuid>.enc`).
   - **Format Processors (`evidence/processors.py`)**: Dispatches PNG/JPG (Tesseract OCR + EXIF), PDF (PyMuPDF text + OCR fallback), TXT, EML (`email.parser`), and CSV (`csv.DictReader`).
   - **Entity Extractor (`extraction/entity_extractor.py`)**: Extracts and normalizes 14 entity types using deterministic regex rules + spaCy `en_core_web_sm` NER while preserving raw values and source locations.
   - **Timeline Engine (`timeline/timeline_engine.py`)**: Extracts timestamps, enforces `MISSING` when absent, and flags `CONFLICTING` timestamps across matching transaction references.
   - **Contradiction Engine (`contradiction_engine/`)**: Runs 6 modular analyzers (`timestamp`, `entity`, `transaction`, `url`, `duplicate`, `chronology`), assigns `HIGH`/`MEDIUM`/`LOW` severity, and preserves resolution history.
   - **Graph & Relationship Engine (`graph/relationship_engine.py`, `graph/graph_engine.py`)**: Builds a NetworkX `MultiDiGraph`, derives hybrid Exact/Normalized/Fuzzy/Contextual relationships (`AI_SUGGESTED`/`UNCERTAIN`/`CONFLICTING`), and supports `VERIFIED`, `REJECTED`, `USER_LINKED`, and `UNDO`.
   - **Investigation Assistant (`assistant/tools.py`, `assistant/assistant_service.py`)**: Incident-scoped NL assistant backed by 9 structured forensic tools, `[E001]` source citations, prompt-injection defense, and deterministic fallback.
   - **Gap Intelligence (`gaps/gap_engine.py`)**: Evaluates the `ONLINE_BANKING_IMPERSONATION` profile and computes transparent completeness scores.
   - **Summary & Reports (`ai/summary_engine.py`, `reports/report_service.py`)**: Produces 4-part structured summaries (deterministic by default, optional OpenAI-compatible refinement) and ReportLab PDF + JSON exports including contradictions.

4. **Database Layer (`server/app/models/`, `server/migrations/`)**
   - 14 normalized SQLAlchemy tables managed with Alembic (`users`, `incidents`, `evidence_files`, `extracted_entities`, `incident_events`, `evidence_relationships`, `evidence_gaps`, `integrity_checks`, `audit_logs`, `report_exports`, `contradictions`, `contradiction_resolutions`, `investigation_conversations`, `investigation_messages`).
