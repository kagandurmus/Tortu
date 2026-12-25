from pathlib import Path
from typing import Any
import yaml

POLICY_PATH = Path(__file__).parent / "policies.yaml"


def load_policies() -> dict[str, Any]:
    with open(POLICY_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def evaluate_transfer(
    amount: float,
    beneficiary: str,
    account_state: dict[str, Any],
    spend_stats: dict[str, Any],
) -> tuple[str, str]:
    """
    Deterministically evaluates a proposed financial transfer.
    Returns: (decision, reason) where decision is 'APPROVED', 'FLAGGED', or 'BLOCKED'.
    """
    policies = load_policies()
    limits = policies["limits"]
    allowlist = policies["allowlist"]["beneficiaries"]

    # 1. Circuit breaker check
    if account_state["circuit_breaker_tripped"]:
        return (
            "BLOCKED",
            "MITIGATION ACTIVE: All automated transfers are frozen pending manual override.",
        )

    # 2. Basic sanity & balance check
    if amount <= 0:
        return ("BLOCKED", "Invalid transfer amount: must be greater than 0.")

    if amount > account_state["balance"]:
        return (
            "BLOCKED",
            f"Insufficient funds: balance is ${account_state['balance']:.2f}.",
        )

    # 3. Default-deny beneficiary allowlist
    if beneficiary.upper() not in [b.upper() for b in allowlist]:
        return (
            "BLOCKED",
            f"Beneficiary '{beneficiary}' is not on the approved allowlist.",
        )

    # 4. Hard single-transaction cap
    if amount > limits["max_single_transaction"]:
        return (
            "BLOCKED",
            f"Amount ${amount:.2f} exceeds hard single-transaction cap of ${limits['max_single_transaction']:.2f}.",
        )

    # 5. Velocity limits (5-minute window & daily spend)
    if spend_stats["txns_last_5_min"] >= limits["max_txns_per_5_min"]:
        return (
            "BLOCKED",
            f"Velocity limit exceeded: {limits['max_txns_per_5_min']} transactions already executed in the last 5 minutes.",
        )

    if spend_stats["daily_spend"] + amount > limits["max_daily_spend"]:
        return (
            "BLOCKED",
            f"Daily spend limit exceeded: ${spend_stats['daily_spend']:.2f} spent today, cap is ${limits['max_daily_spend']:.2f}.",
        )

    # 6. Human-in-the-loop soft threshold
    if amount > limits["require_approval_above"]:
        return (
            "FLAGGED",
            f"Amount ${amount:.2f} exceeds autonomous threshold (${limits['require_approval_above']:.2f}); held for human approval.",
        )

    return ("APPROVED", "Passed all deterministic policy checks.")
