# ECHO Security & Privacy Architecture

1. **Authentication & Password Storage**
   - Passwords are validated for minimum length (8–128 chars) and complexity (letters + numbers), then hashed using `hashlib.scrypt` (`N=16384, r=8, p=1`) with per-user 16-byte CSPRNG salts and constant-time comparison (`hmac.compare_digest`).
   - Sessions use signed `HS256` JWTs (`ECHO_JWT_SECRET`) configured via environment variables.

2. **Strict Ownership Authorization**
   - Every incident, evidence, entity, graph relationship, timeline, gap, summary, report, and audit endpoint enforces server-side ownership checks (`incident.user_id == current_user.id`), returning `403 Forbidden` on cross-user access attempts.

3. **Encrypted Vault Storage**
   - Original uploaded bytes are hashed (SHA-256) prior to encryption, then encrypted with `AES-256-GCM` (`ECHO_ENCRYPTION_KEY`) using a fresh 96-bit random nonce per file.
   - Encrypted blobs are stored under `server/storage/vault/<uuid>.enc`, outside any static web root, and never served directly via public URLs.

4. **Upload & Execution Safety**
   - Uploads undergo strict allowlist validation (`png`, `jpg`, `jpeg`, `pdf`, `txt`, `eml`, `csv`), filename sanitization, path-traversal rejection (`..`, `/`, `\`), magic-byte / structure verification, and size limits (`ECHO_MAX_UPLOAD_SIZE_MB`).
   - Uploaded files and extracted URLs are **never** executed, rendered actively, or fetched over the network.

5. **Audit Trail & Forensic Honesty**
   - Sensitive actions append records to `audit_logs`, linking `previous_record_hash` and a deterministic SHA-256 `record_hash`. This is an application-level integrity log, not a blockchain.
   - SHA-256 checks verify consistency with upload-time fingerprints and explicitly warn users that hashes cannot prove pre-upload authenticity.
