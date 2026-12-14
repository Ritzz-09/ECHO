from __future__ import annotations

import io
from collections import defaultdict
from itertools import combinations
from typing import Dict, List, Optional

from PIL import Image
from rapidfuzz import fuzz

from app.models.evidence import EvidenceFile
from app.services.contradiction_engine.types import ContradictionCandidate
from app.services.integrity.vault_service import decrypt_evidence_bytes


def _compute_image_ahash(ev: EvidenceFile) -> Optional[int]:
    if ev.file_format not in {"PNG", "JPG"}:
        return None
    try:
        raw = decrypt_evidence_bytes(ev)
        img = Image.open(io.BytesIO(raw)).convert("L").resize((8, 8))
        pixels = list(img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata())
        avg = sum(pixels) / len(pixels)
        bits = 0
        for idx, p in enumerate(pixels):
            if p >= avg:
                bits |= 1 << idx
        return bits
    except Exception:
        return None


def analyze_duplicate_evidence(files: List[EvidenceFile]) -> List[ContradictionCandidate]:
    """
    Detect:
      1. Exact file duplicates via SHA-256 hash.
      2. Similar screenshots via 64-bit perceptual average hash (Hamming distance <= 6).
      3. Near-duplicate extracted text via RapidFuzz (>= 92%).
    """
    results: List[ContradictionCandidate] = []
    seen_fp = set()

    # 1. Exact SHA-256 duplicates
    by_sha: Dict[str, List[EvidenceFile]] = defaultdict(list)
    for f in files:
        by_sha[f.sha256_hash].append(f)

    exact_dup_pairs = set()
    for sha, flist in by_sha.items():
        if len(flist) < 2:
            continue
        for a, b in combinations(flist, 2):
            ids = sorted([a.id, b.id])
            exact_dup_pairs.add((ids[0], ids[1]))
            fp = f"DUP_SHA::{sha}::{ids[0]}::{ids[1]}"
            if fp not in seen_fp:
                seen_fp.add(fp)
                results.append(
                    ContradictionCandidate(
                        category="DUPLICATE_EVIDENCE",
                        severity="LOW",
                        confidence=1.0,
                        fingerprint=fp,
                        affected_evidence_ids=ids,
                        conflicting_values=[
                            {
                                "evidence_id": a.id,
                                "evidence_filename": a.original_filename,
                                "field": "sha256_hash",
                                "raw_value": sha,
                                "normalized_value": sha,
                                "source_location": "file_bytes",
                            },
                            {
                                "evidence_id": b.id,
                                "evidence_filename": b.original_filename,
                                "field": "sha256_hash",
                                "raw_value": sha,
                                "normalized_value": sha,
                                "source_location": "file_bytes",
                            },
                        ],
                        source_locations=["file_bytes", "file_bytes"],
                        explanation=(
                            f"Exact duplicate file detected: '{a.original_filename}' and '{b.original_filename}' "
                            f"have identical SHA-256 fingerprints ({sha[:16]}...)."
                        ),
                    )
                )

    # 2. Perceptual screenshot similarity (distinct SHA-256)
    ahashes: Dict[str, int] = {}
    for f in files:
        ah = _compute_image_ahash(f)
        if ah is not None:
            ahashes[f.id] = ah

    ev_map = {f.id: f for f in files}
    for id_a, id_b in combinations(sorted(ahashes.keys()), 2):
        if (id_a, id_b) in exact_dup_pairs:
            continue
        hamming = (ahashes[id_a] ^ ahashes[id_b]).bit_count()
        if hamming <= 6:
            fp = f"DUP_PHASH::{id_a}::{id_b}"
            if fp not in seen_fp:
                seen_fp.add(fp)
                fa, fb = ev_map[id_a], ev_map[id_b]
                results.append(
                    ContradictionCandidate(
                        category="DUPLICATE_EVIDENCE",
                        severity="LOW",
                        confidence=round(1.0 - hamming / 64.0, 2),
                        fingerprint=fp,
                        affected_evidence_ids=[id_a, id_b],
                        conflicting_values=[
                            {
                                "evidence_id": id_a,
                                "evidence_filename": fa.original_filename,
                                "field": "perceptual_hash",
                                "raw_value": hex(ahashes[id_a]),
                                "normalized_value": f"hamming_distance={hamming}",
                                "source_location": "image_pixels",
                            },
                            {
                                "evidence_id": id_b,
                                "evidence_filename": fb.original_filename,
                                "field": "perceptual_hash",
                                "raw_value": hex(ahashes[id_b]),
                                "normalized_value": f"hamming_distance={hamming}",
                                "source_location": "image_pixels",
                            },
                        ],
                        source_locations=["image_pixels", "image_pixels"],
                        explanation=(
                            f"Visually similar images detected: '{fa.original_filename}' and '{fb.original_filename}' "
                            f"have different SHA-256 hashes but closely matching perceptual hashes (Hamming distance {hamming}/64)."
                        ),
                    )
                )

    # 3. Near-duplicate extracted text (distinct SHA-256)
    for a, b in combinations(files, 2):
        ids = sorted([a.id, b.id])
        if (ids[0], ids[1]) in exact_dup_pairs:
            continue
        ta = (a.extracted_text or "").strip()
        tb = (b.extracted_text or "").strip()
        if len(ta) >= 40 and len(tb) >= 40:
            sim = fuzz.ratio(ta, tb)
            if sim >= 92:
                fp = f"DUP_TEXT::{ids[0]}::{ids[1]}"
                if fp not in seen_fp:
                    seen_fp.add(fp)
                    results.append(
                        ContradictionCandidate(
                            category="DUPLICATE_EVIDENCE",
                            severity="LOW",
                            confidence=round(sim / 100.0, 2),
                            fingerprint=fp,
                            affected_evidence_ids=ids,
                            conflicting_values=[
                                {
                                    "evidence_id": a.id,
                                    "evidence_filename": a.original_filename,
                                    "field": "extracted_text_similarity",
                                    "raw_value": ta[:120],
                                    "normalized_value": f"{sim:.1f}% similar",
                                    "source_location": "extracted_text",
                                },
                                {
                                    "evidence_id": b.id,
                                    "evidence_filename": b.original_filename,
                                    "field": "extracted_text_similarity",
                                    "raw_value": tb[:120],
                                    "normalized_value": f"{sim:.1f}% similar",
                                    "source_location": "extracted_text",
                                },
                            ],
                            source_locations=["extracted_text", "extracted_text"],
                            explanation=(
                                f"Potentially duplicated content: '{a.original_filename}' and '{b.original_filename}' "
                                f"have distinct file hashes but {sim:.1f}% identical extracted text."
                            ),
                        )
                    )

    return results
