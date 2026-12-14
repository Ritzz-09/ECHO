# ECHO Backend API Reference

Interactive OpenAPI documentation is available at `http://127.0.0.1:8000/docs` when running the FastAPI server.

## Health
- `GET /api/health` — Database connectivity and optional LLM configuration status.

## Authentication
- `POST /api/auth/register` — Register account (`email`, `password`, `full_name`) -> JWT bearer token.
- `POST /api/auth/login` — Authenticate -> JWT bearer token.
- `GET /api/auth/me` — Current authenticated user profile.

## Dashboard & Demo
- `GET /api/dashboard/summary` — Live database counts, distributions, activity timeline, and recent incidents.
- `POST /api/demo/load` — Seeds the 6-artifact *Online Banking Impersonation Fraud* demo scenario if not already present.
- `POST /api/demo/reset` — Re-seeds a clean demo incident for repeatable demonstrations.

## Incidents
- `POST /api/incidents` — Create incident.
- `GET /api/incidents` — List user's incidents.
- `GET /api/incidents/{incident_id}` — Get incident detail.
- `PUT /api/incidents/{incident_id}` — Update incident metadata.
- `DELETE /api/incidents/{incident_id}` — Delete incident and encrypted vault artifacts.

## Evidence & Integrity
- `POST /api/incidents/{incident_id}/evidence` — Validate, hash (SHA-256), AES-GCM encrypt, store, and process evidence (`PNG`, `JPG`, `PDF`, `TXT`, `EML`, `CSV`).
- `GET /api/incidents/{incident_id}/evidence` — List incident evidence.
- `GET /api/evidence/{evidence_id}` — Evidence detail + extracted text.
- `GET /api/evidence/{evidence_id}/download` — Authorized decryption stream of preserved original bytes.
- `POST /api/evidence/{evidence_id}/process` — Re-run processor and intelligence engines.
- `POST /api/evidence/{evidence_id}/verify-integrity` — Decrypt original and verify SHA-256 (`MATCH` / `MISMATCH` / `UNAVAILABLE`).
- `POST /api/evidence/{evidence_id}/simulate-tamper-copy` — Demonstrate mismatch on an isolated in-memory modified copy without altering the original.
- `GET /api/incidents/{incident_id}/entities` — List all source-linked extracted entities.

## Continuity Graph
- `GET /api/incidents/{incident_id}/graph` — Return NetworkX-built nodes (`EVIDENCE`, `ENTITY`, `EVENT`) and relationships.
- `POST /api/incidents/{incident_id}/relationships` — Manually create a `USER_LINKED` relationship.
- `PATCH /api/relationships/{relationship_id}/review` — Review relationship (`APPROVE` -> `VERIFIED`, `REJECT` -> `REJECTED`, `UNCERTAIN`).
- `DELETE /api/relationships/{relationship_id}` — Delete relationship.

## Timeline, Gaps, Summary, Reports & Audit
- `GET /api/incidents/{incident_id}/timeline` — Chronological events (`?precision=EXACT|APPROXIMATE|DATE_ONLY|MISSING|CONFLICTING`).
- `GET /api/incidents/{incident_id}/gaps` — Evidence Gap Intelligence report & completeness score.
- `POST /api/incidents/{incident_id}/analyze-gaps` — Re-run deterministic gap rules.
- `POST /api/incidents/{incident_id}/gaps/{gap_id}/status` — Update requirement status (e.g., `NOT_APPLICABLE`).
- `GET /api/incidents/{incident_id}/summary` — 4-section separated summary (Extracted, User-Provided, System Interpretation, Unresolved).
- `POST /api/incidents/{incident_id}/reports` — Generate `PDF` or `JSON` report.
- `GET /api/incidents/{incident_id}/reports` — List generated reports.
- `GET /api/reports/{report_id}/download` — Authorized download of generated report.
- `GET /api/incidents/{incident_id}/audit` — Hash-linked incident audit trail.
- `GET /api/audit/me` — Global account audit trail.
