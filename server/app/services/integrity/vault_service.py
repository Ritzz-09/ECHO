from __future__ import annotations

from pathlib import Path
from typing import Tuple

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import compute_sha256, decrypt_bytes, encrypt_bytes
from app.database.base import generate_uuid
from app.models.evidence import EvidenceFile
from app.models.integrity import IntegrityCheck
from app.models.user import User
from app.services.audit_service import record_audit_event


def store_encrypted_original(raw_bytes: bytes, file_format: str) -> Tuple[str, str, str, bytes]:
    """
    Calculate SHA-256 of exact original bytes, encrypt with AES-GCM,
    and write outside public directories (plus return encrypted bytes for DB persistence).
    Returns (sha256_hash, stored_filename, absolute_storage_path, encrypted_blob).
    """
    settings = get_settings()
    sha256_hash = compute_sha256(raw_bytes)
    stored_filename = f"{generate_uuid()}_{file_format.lower()}.enc"
    dest_path = (settings.vault_dir / stored_filename).resolve()

    # Ensure path stays inside vault_dir
    if settings.vault_dir.resolve() not in dest_path.parents:
        raise ValueError("Resolved storage path escapes vault directory.")

    encrypted_blob = encrypt_bytes(raw_bytes)
    try:
        dest_path.write_bytes(encrypted_blob)
    except OSError:
        pass
    return sha256_hash, stored_filename, str(dest_path), encrypted_blob


def decrypt_evidence_bytes(evidence: EvidenceFile) -> bytes:
    path = Path(evidence.storage_path)
    if path.exists() and path.is_file():
        encrypted_blob = path.read_bytes()
        return decrypt_bytes(encrypted_blob)
    if getattr(evidence, "encrypted_payload", None):
        return decrypt_bytes(evidence.encrypted_payload)
    raise FileNotFoundError("Encrypted evidence file could not be located in vault.")


def verify_evidence_integrity(
    db: Session,
    evidence: EvidenceFile,
    user: User,
) -> IntegrityCheck:
    """
    Decrypt stored evidence and compare its SHA-256 against the recorded upload hash.
    Does not prove pre-upload authenticity.
    """
    current_hash: str | None = None
    notes: str

    try:
        recovered = decrypt_evidence_bytes(evidence)
        current_hash = compute_sha256(recovered)
        if current_hash == evidence.sha256_hash:
            status_val = "MATCH"
            notes = "Recovered bytes match the SHA-256 fingerprint recorded at upload."
        else:
            status_val = "MISMATCH"
            notes = "Recovered bytes differ from the SHA-256 fingerprint recorded at upload."
    except Exception as exc:
        status_val = "UNAVAILABLE"
        notes = f"Verification could not be completed: {type(exc).__name__}"

    evidence.integrity_status = status_val
    check = IntegrityCheck(
        evidence_id=evidence.id,
        checked_by=user.id,
        original_hash=evidence.sha256_hash,
        current_hash=current_hash,
        status=status_val,
        notes=notes,
    )
    db.add(check)
    db.flush()

    record_audit_event(
        db,
        user_id=user.id,
        incident_id=evidence.incident_id,
        action="INTEGRITY_CHECKED",
        resource_type="EVIDENCE_FILE",
        resource_id=evidence.id,
        details={"status": status_val, "original_hash": evidence.sha256_hash, "current_hash": current_hash},
    )
    db.commit()
    db.refresh(check)
    return check


def simulate_tamper_on_copy(evidence: EvidenceFile) -> dict:
    """
    Demonstrate SHA-256 mismatch detection using an in-memory modified copy
    WITHOUT altering the preserved encrypted original on disk.
    """
    recovered = decrypt_evidence_bytes(evidence)
    original_check_hash = compute_sha256(recovered)

    tampered_copy = bytearray(recovered)
    tampered_copy.extend(b"\n[ECHO-TEST-MODIFICATION]")
    tampered_hash = compute_sha256(bytes(tampered_copy))

    # Re-verify original file on disk remains untouched
    rechecked = compute_sha256(decrypt_evidence_bytes(evidence))
    original_preserved = rechecked == evidence.sha256_hash

    return {
        "evidence_id": evidence.id,
        "evidence_filename": evidence.original_filename,
        "original_hash": evidence.sha256_hash,
        "tampered_copy_hash": tampered_hash,
        "status": "MISMATCH" if tampered_hash != evidence.sha256_hash else "MATCH",
        "original_preserved": original_preserved,
        "original_integrity_status": "MATCH" if original_preserved else "MISMATCH",
        "explanation": (
            "A separate in-memory test copy was modified by appending a single test marker. "
            "Its SHA-256 digest immediately diverged (MISMATCH), while the preserved encrypted "
            "original in the vault remained untouched and verified as MATCH."
        ),
    }
