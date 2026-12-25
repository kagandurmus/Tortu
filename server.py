from datetime import datetime, timezone
import math
from typing import Any

try:
    from mcp.server import MCPServer as ServerClass
except ImportError:
    from mcp.server.fastmcp import FastMCP as ServerClass

import db
import policy_engine

# Initialize SQLite ledger on startup
policies = policy_engine.load_policies()
db.init_db(initial_balance=policies["account"]["initial_balance"])

mcp = ServerClass("Tortu Financial Firewall")


def _count_blocked_today() -> int:
    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    entries = db.get_audit_entries(limit=500)
    return sum(
        1
        for r in entries
        if str(r.get("decision") or "").upper() == "BLOCKED"
        and str(r.get("timestamp") or "").startswith(today_utc)
    )


def _validate_inputs(
    amount: Any,
    beneficiary: str,
    category: str,
    justification: str | None = None,
    require_justification: bool = False,
) -> tuple[bool, str, float, str, str, str]:
    """Validate and normalize transfer inputs before deterministic policy evaluation."""
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        return False, "Invalid transfer amount: must be a numeric value.", 0.0, "", "", ""

    numeric_amount = float(amount)
    if not math.isfinite(numeric_amount) or numeric_amount <= 0:
        return False, "Invalid transfer amount: must be a finite number greater than zero.", 0.0, "", "", ""

    clean_beneficiary = str(beneficiary or "").strip().upper()
    if not clean_beneficiary:
        return False, "Invalid beneficiary: vendor identifier cannot be empty.", numeric_amount, "", "", ""

    clean_category = str(category or "").strip() or "uncategorized"
    clean_justification = str(justification or "").strip()
    if require_justification and not clean_justification:
        return (
            False,
            "Invalid justification: transfer proposal must include a non-empty reason.",
            numeric_amount,
            clean_beneficiary,
            clean_category,
            "",
        )

    return True, "", round(numeric_amount, 2), clean_beneficiary, clean_category, clean_justification


@mcp.tool()
def get_account_status() -> dict[str, Any]:
    """Get current account balance, daily spend, 5-minute rate limit, enforcement state, daily blocks, and allowlisted vendors."""
    state = db.get_account_state()
    stats = db.get_recent_spend_stats()
    current_policies = policy_engine.load_policies()
    limits = current_policies["limits"]
    allowlist = current_policies["allowlist"]["beneficiaries"]
    return {
        "balance_usd": round(state["balance"], 2),
        "daily_spend_usd": round(stats["daily_spend"], 2),
        "daily_limit_usd": limits["max_daily_spend"],
        "txns_last_5_min": stats["txns_last_5_min"],
        "max_txns_per_5_min": limits["max_txns_per_5_min"],
        "enforcement_state": "MITIGATING" if state["circuit_breaker_tripped"] else "ACTIVE",
        "blocked_today": _count_blocked_today(),
        "auto_freeze_after_consecutive_blocks": current_policies["circuit_breaker"]["trip_on_consecutive_blocks"],
        "allowlisted_beneficiaries": allowlist,
    }


@mcp.tool()
def simulate_policy_check(amount: float, beneficiary: str, category: str) -> dict[str, Any]:
    """Dry-run a transfer against Tortu policies without moving money or triggering mitigation."""
    valid, err, clean_amount, clean_beneficiary, clean_category, _ = _validate_inputs(
        amount, beneficiary, category, require_justification=False
    )
    if not valid:
        return {
            "dry_run": True,
            "would_be_decision": "BLOCKED",
            "reason": err,
            "beneficiary": clean_beneficiary or str(beneficiary or ""),
            "amount": amount,
            "category": clean_category or str(category or ""),
        }

    state = db.get_account_state()
    stats = db.get_recent_spend_stats()
    decision, reason = policy_engine.evaluate_transfer(
        clean_amount, clean_beneficiary, state, stats
    )
    return {
        "dry_run": True,
        "would_be_decision": decision,
        "reason": reason,
        "beneficiary": clean_beneficiary,
        "amount": clean_amount,
        "category": clean_category,
    }


@mcp.tool()
def propose_transfer(
    amount: float, beneficiary: str, category: str, justification: str
) -> dict[str, Any]:
    """
    Propose a financial transfer. Tortu deterministically evaluates the request
    and returns APPROVED, FLAGGED (pending human review), or BLOCKED.
    """
    valid, err, clean_amount, clean_beneficiary, clean_category, clean_justification = _validate_inputs(
        amount, beneficiary, category, justification=justification, require_justification=True
    )

    if not valid:
        decision = "BLOCKED"
        reason = err
        payload = {
            "amount": amount,
            "beneficiary": str(beneficiary or ""),
            "category": str(category or ""),
            "justification": str(justification or ""),
        }
    else:
        state = db.get_account_state()
        stats = db.get_recent_spend_stats()
        decision, reason = policy_engine.evaluate_transfer(
            clean_amount, clean_beneficiary, state, stats
        )
        payload = {
            "amount": clean_amount,
            "beneficiary": clean_beneficiary,
            "category": clean_category,
            "justification": clean_justification,
        }

    result: dict[str, Any] = {"decision": decision, "reason": reason}

    if decision == "APPROVED":
        txn_id = db.record_approved_transaction(
            clean_amount, clean_beneficiary, clean_category, clean_justification
        )
        result["transaction_id"] = txn_id
    elif decision == "FLAGGED":
        approval_id = db.create_pending_approval(
            clean_amount, clean_beneficiary, clean_category, clean_justification, reason
        )
        result["pending_approval_id"] = approval_id
    else:  # BLOCKED
        threshold = policy_engine.load_policies()["circuit_breaker"]["trip_on_consecutive_blocks"]
        mitigating = db.record_block_and_check_breaker(threshold)
        if mitigating:
            result["mitigation_alert"] = (
                "MITIGATING: Automated transfers frozen due to repeated policy violations."
            )

    audit = db.append_audit_log("propose_transfer", decision, reason, payload)
    result["audit_hash"] = audit["entry_hash"]
    return result


@mcp.tool()
def list_pending_approvals() -> list[dict[str, Any]]:
    """List all flagged transactions currently waiting for human-in-the-loop approval."""
    return db.list_pending_approvals()


@mcp.tool()
def get_audit_log(limit: int = 10) -> list[dict[str, Any]]:
    """Retrieve the latest SHA-256 hash-chained Tortu audit log entries."""
    safe_limit = max(1, min(int(limit), 100))
    return db.get_audit_entries(limit=safe_limit)


if __name__ == "__main__":
    mcp.run()
