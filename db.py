import hashlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).parent / "tortu.db"



def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(initial_balance: float = 10000.00) -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS account_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                balance REAL NOT NULL,
                circuit_breaker_tripped INTEGER NOT NULL DEFAULT 0,
                consecutive_blocks INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                amount REAL NOT NULL,
                beneficiary TEXT NOT NULL,
                category TEXT NOT NULL,
                justification TEXT NOT NULL,
                status TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS pending_approvals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                amount REAL NOT NULL,
                beneficiary TEXT NOT NULL,
                category TEXT NOT NULL,
                justification TEXT NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'PENDING'
            );

            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                action TEXT NOT NULL,
                decision TEXT NOT NULL,
                reason TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                prev_hash TEXT NOT NULL,
                entry_hash TEXT NOT NULL
            );
            """
        )
        row = conn.execute("SELECT id FROM account_state WHERE id = 1").fetchone()
        if not row:
            conn.execute(
                "INSERT INTO account_state (id, balance, circuit_breaker_tripped, consecutive_blocks) VALUES (1, ?, 0, 0)",
                (initial_balance,),
            )


def get_account_state() -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM account_state WHERE id = 1").fetchone()
        return dict(row)


def get_recent_spend_stats() -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    five_min_ago = (now - timedelta(minutes=5)).isoformat()
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()

    with get_conn() as conn:
        daily_spend = conn.execute(
            "SELECT COALESCE(SUM(amount), 0.0) FROM transactions WHERE status = 'APPROVED' AND timestamp >= ?",
            (start_of_day,),
        ).fetchone()[0]

        recent_txns = conn.execute(
            "SELECT COUNT(*) FROM transactions WHERE status = 'APPROVED' AND timestamp >= ?",
            (five_min_ago,),
        ).fetchone()[0]

    return {"daily_spend": float(daily_spend), "txns_last_5_min": int(recent_txns)}


def record_approved_transaction(
    amount: float, beneficiary: str, category: str, justification: str
) -> int:
    ts = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        conn.execute(
            "UPDATE account_state SET balance = balance - ?, consecutive_blocks = 0 WHERE id = 1",
            (amount,),
        )
        cur = conn.execute(
            "INSERT INTO transactions (timestamp, amount, beneficiary, category, justification, status) VALUES (?, ?, ?, ?, ?, 'APPROVED')",
            (ts, amount, beneficiary, category, justification),
        )
        return int(cur.lastrowid)


def record_block_and_check_breaker(trip_threshold: int) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT consecutive_blocks FROM account_state WHERE id = 1"
        ).fetchone()
        new_count = int(row["consecutive_blocks"]) + 1
        tripped = 1 if new_count >= trip_threshold else 0
        conn.execute(
            "UPDATE account_state SET consecutive_blocks = ?, circuit_breaker_tripped = MAX(circuit_breaker_tripped, ?) WHERE id = 1",
            (new_count, tripped),
        )
        return bool(tripped)


def create_pending_approval(
    amount: float, beneficiary: str, category: str, justification: str, reason: str
) -> int:
    ts = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO pending_approvals (timestamp, amount, beneficiary, category, justification, reason) VALUES (?, ?, ?, ?, ?, ?)",
            (ts, amount, beneficiary, category, justification, reason),
        )
        return int(cur.lastrowid)


def list_pending_approvals() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM pending_approvals WHERE status = 'PENDING' ORDER BY id DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def append_audit_log(
    action: str, decision: str, reason: str, payload: dict[str, Any]
) -> dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()
    payload_json = json.dumps(payload, sort_keys=True)

    with get_conn() as conn:
        last = conn.execute(
            "SELECT entry_hash FROM audit_log ORDER BY id DESC LIMIT 1"
        ).fetchone()
        prev_hash = last["entry_hash"] if last else "GENESIS"

        raw = f"{ts}|{action}|{decision}|{reason}|{payload_json}|{prev_hash}"
        entry_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()

        conn.execute(
            "INSERT INTO audit_log (timestamp, action, decision, reason, payload_json, prev_hash, entry_hash) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (ts, action, decision, reason, payload_json, prev_hash, entry_hash),
        )

    return {
        "timestamp": ts,
        "decision": decision,
        "reason": reason,
        "entry_hash": entry_hash[:16] + "...",
    }


def get_audit_entries(limit: int = 10) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, timestamp, action, decision, reason, payload_json, prev_hash, entry_hash FROM audit_log ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
    
def resolve_pending_approval(approval_id: int, approve: bool) -> dict[str, Any]:
    """Approve or deny a FLAGGED transaction from the human-in-the-loop dashboard."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM pending_approvals WHERE id = ? AND status = 'PENDING'",
            (approval_id,),
        ).fetchone()
        if not row:
            return {"ok": False, "message": "Pending approval not found or already resolved."}

        new_status = "APPROVED" if approve else "DENIED"
        conn.execute(
            "UPDATE pending_approvals SET status = ? WHERE id = ?",
            (new_status, approval_id),
        )

    payload = {
        "approval_id": approval_id,
        "amount": row["amount"],
        "beneficiary": row["beneficiary"],
        "category": row["category"],
    }

    if approve:
        record_approved_transaction(
            row["amount"], row["beneficiary"], row["category"], row["justification"]
        )
        append_audit_log(
            "human_approval",
            "APPROVED",
            f"Human operator approved pending transfer #{approval_id}.",
            payload,
        )
    else:
        append_audit_log(
            "human_approval",
            "DENIED",
            f"Human operator denied pending transfer #{approval_id}.",
            payload,
        )

    return {"ok": True, "status": new_status}


def reset_circuit_breaker() -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE account_state SET circuit_breaker_tripped = 0, consecutive_blocks = 0 WHERE id = 1"
        )
    append_audit_log(
        "mitigation_cleared",
        "CLEARED",
        "Human operator cleared active mitigation and restored ACTIVE state.",
        {},
    )


def get_recent_transactions(limit: int = 15) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM transactions ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


def verify_audit_chain() -> tuple[bool, str]:
    """Re-computes every SHA-256 hash in audit_log to prove zero tampering."""
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM audit_log ORDER BY id ASC").fetchall()

    expected_prev = "GENESIS"
    for row in rows:
        if row["prev_hash"] != expected_prev:
            return False, f"Chain broken at entry #{row['id']} (prev_hash mismatch)."
        raw = f"{row['timestamp']}|{row['action']}|{row['decision']}|{row['reason']}|{row['payload_json']}|{row['prev_hash']}"
        computed = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        if computed != row["entry_hash"]:
            return False, f"Tampering detected at entry #{row['id']} (hash mismatch)."
        expected_prev = computed

    return True, f"Verified {len(rows)} audit entries. Cryptographic chain intact."

