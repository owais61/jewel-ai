"""Design record rules. Records are append-only (also enforced by DB triggers)."""
import hashlib
from datetime import datetime, timezone
from pathlib import Path


def can_approve(design) -> tuple[bool, str]:
    if design["status"] == "Approved":
        return False, "Already approved"
    if design["status"] == "Under review":
        return False, "Waiting for human review"
    if design["status"] == "Rejected":
        return False, "Rejected by the reviewer"
    if not design["scan_complete"]:
        return False, "Similarity scan not completed"
    if design["quality"] != "Pass":
        return False, "Quality check failed"
    if design["similarity_level"] == "High":
        return False, "High similarity: regenerate or send for review"
    return True, ""


def fingerprint(image_path: Path) -> str:
    """SHA-256 of the image file. Embedding-based fingerprint comes in Phase 2."""
    return hashlib.sha256(Path(image_path).read_bytes()).hexdigest()


def next_record_id(conn, tenant_id: str, now: datetime) -> str:
    year = now.year
    prefix = f"DR-{tenant_id}-{year}-"
    count = conn.execute(
        "SELECT COUNT(*) FROM records WHERE record_id LIKE ?", (prefix + "%",)
    ).fetchone()[0]
    return f"{prefix}{count + 1:04d}"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)
