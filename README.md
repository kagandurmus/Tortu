# Tortu

**Tortu — MCP Payment Guardrails for AI Agents**

<p align="center">
  <img src="./tortu-logo.png" alt="Tortu Logo" width="450" />
</p>


---

## The Problem

AI agents can now read invoices and trigger payments via tool-calling protocols. Relying on an LLM to police itself fails under hallucination, misread invoices, and prompt-injection attacks—one manipulated prompt can drain an operating account.

## The Solution

**Tortu** sits between the AI agent and the financial ledger over the Model Context Protocol (MCP). It enforces one rule: **an AI request is a proposal, not an authorization.**

Every transfer proposal is checked deterministically outside the model against `policies.yaml`:
- **Auto-Approve (`<= $200.00`):** Allowlisted vendor within daily and 5-minute rate limits executes immediately.
- **Human-in-the-Loop (`$200.01 – $500.00`):** Held as `FLAGGED` in the Operator Console until a human clicks **Approve** or **Deny**.
- **Hard Block & Auto-Freeze (`> $500.00` or rule violation):** Rejected with zero funds moved. Three consecutive blocks trip `MITIGATING` mode, freezing all automated transfers until an operator clicks **Clear Mitigation**.
- **Tamper-Evident Audit Chain:** Every decision (`APPROVED`, `FLAGGED`, `BLOCKED`, `DENIED`, `CLEARED`) is appended to a SHA-256 hash-chained log verifiable in one click via **Verify Audit Chain**.

```text
AI Agent (Claude Desktop / Demo)
        │  MCP (propose_transfer)
        ▼
┌──────────────────────────────────────────────────────────┐
│                     TORTU FIREWALL                       │
│  1. Input & Policy Gate   (allowlist, caps, rate limit)  │
│  2. Circuit Breaker       (3 blocks -> MITIGATING)       │
│  3. SHA-256 Audit Chain   (append-only SQLite log)       │
└───────────┬──────────────────┬──────────────────┬────────┘
            ▼                  ▼                  ▼
        APPROVED            FLAGGED            BLOCKED
     Ledger Updated      Human Console      No Funds Moved
```

---

## Default Guardrails (`policies.yaml`)

| Rule | Setting |
| :--- | :--- |
| **Operating Balance** | `$10,000.00` USD (simulated) |
| **Vendor Policy** | Default-deny (`BLOCK` all non-allowlisted vendors) |
| **Autonomous Limit** | Up to `$200.00` |
| **Human Review Range** | `$200.01` – `$500.00` (`FLAGGED`) |
| **Hard Transfer Cap** | Blocked above `$500.00` |
| **Daily Spend Limit** | `$1,000.00` |
| **5-Min Rate Limit** | Max `3` approved transfers every 5 minutes |
| **Auto-Freeze Rule** | `3` consecutive blocks trip `MITIGATING` |

**Allowlisted Vendors:** `AWS_CLOUD`, `VERCEL_INC`, `OPENAI_API`, `FIGMA_CORP`, `ANTHROPIC_API`, `STRIPE_FEES`, `CLOUDFLARE_INC`, `GITHUB_INC`, `SLACK_TECH`, `DATADOG_INC`.

---

## MCP Tools (`server.py`)

No tool allows the agent to edit `policies.yaml`, approve its own transfers, clear mitigation, or modify audit rows.

| Tool | Function |
| :--- | :--- |
| `get_account_status` | Returns balance, daily spend, 5-min rate limit, state, `blocked_today`, and allowlisted vendors. |
| `simulate_policy_check` | Dry-runs a transfer without moving funds or tripping the breaker. |
| `propose_transfer` | Evaluates a transfer (`APPROVED`, `FLAGGED`, or `BLOCKED`) and writes to the SHA-256 audit log. |
| `list_pending_approvals` | Lists `FLAGGED` transfers awaiting human review. |
| `get_audit_log` | Returns recent hash-chained audit entries. |

---

## Security Boundaries

- **Prompt-Injection Resistant:** Policy enforcement runs deterministically in Python outside the LLM; prompts cannot overwrite rules or approve held transfers.
- **Input & Structuring Defense:** Invalid, zero, negative, or non-finite amounts are deterministically blocked. Rapid small-transfer structuring is capped by the 5-minute rate limit and daily budget.
- **Deployment & Audit Scope:** Locally, Tortu assumes the AI client does not have direct filesystem write access to `policies.yaml` or `tortu.db`. Displaying SHA-256 hashes is safe (one-way public fingerprints) and detects single-row tampering; in production, preventing full-database rewrites requires anchoring the chain head to an external write-once store (e.g., S3 Object Lock) or signing entries via KMS/HSM.

---

## Quickstart

Requires Python 3.11+.

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run dashboard.py
```

**Run the automated attack simulation** (second terminal, `.venv` active):

```bash
python attack_demo.py
```

Click **Refresh Data** in the Operator Console (`http://localhost:8501`) to review pending transfers, clear mitigation, and run **Verify Audit Chain**.

**Connect to Claude Desktop (`claude_desktop_config.json`):**

```json
{
  "mcpServers": {
    "tortu": {
      "command": "/absolute/path/to/.venv/bin/python",
      "args": ["/absolute/path/to/server.py"]
    }
  }
}
```

---

## Repository Structure

```text
├── server.py           # MCP server (5 least-privilege tools)
├── policy_engine.py    # Deterministic rule engine
├── policies.yaml       # Spend caps, rate limits, and vendor allowlist
├── db.py               # SQLite ledger, approval queue, breaker, SHA-256 chain
├── dashboard.py        # 2-page Streamlit Operator Console (Overview & Audit/Ledger)
├── attack_demo.py      # Normal, flagged, and prompt-injection simulation script
└── requirements.txt    # Dependencies
```

---

## Disclosure & Disclaimer

- **Built for this challenge:** Tortu was designed and implemented for the Global FinTech Innovation Challenge 2026 using Python, SQLite, Streamlit, and the Model Context Protocol (`mcp`) SDK.
- **AI Assistance:** AI coding and writing assistants were used during development for prototyping, UI styling, and documentation review.
- **Simulated Ledger:** Tortu runs against a local SQLite database (`tortu.db`) with no real banking credentials or live funds connected.

## License

Licensed under the [Apache License 2.0](LICENSE.md).
The license does not grant rights to use the Tortu name or logo.
