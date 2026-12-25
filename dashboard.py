import base64
from datetime import datetime, timezone
import html
from pathlib import Path
import streamlit as st
import db
import policy_engine

LOGO_PATH = Path(__file__).parent / "tortu-logo.png"

st.set_page_config(
    page_title="Tortu | Execution Firewall",
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else None,
    layout="wide",
    initial_sidebar_state="expanded",
)


def get_logo_data_uri(path: Path) -> str:
    if not path.exists():
        return ""
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def count_blocked_today() -> int:
    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    entries = db.get_audit_entries(limit=500)
    return sum(
        1
        for r in entries
        if str(r.get("decision") or "").upper() == "BLOCKED"
        and str(r.get("timestamp") or "").startswith(today_utc)
    )


st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap');

:root {
    --tortu-burgundy: #6D1B2D;
    --tortu-burgundy-dark: #541322;
    --tortu-tint: #FBF5F6;
    --tortu-border-accent: #E8CDD2;
    --surface: #FFFFFF;
    --surface-muted: #F9FAFB;
    --hairline: #E5E7EB;
    --hairline-soft: #F3F4F6;
    --ink: #111827;
    --ink-muted: #6B7280;
}

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    background-color: var(--surface);
    color: var(--ink);
}

/* Hide Deploy/menu/footer individually so the sidebar collapse button stays visible */
#MainMenu,
footer,
[data-testid="stToolbarActions"],
[data-testid="stAppDeployButton"],
[data-testid="stMainMenu"],
[data-testid="stDecoration"] {
    display: none !important;
}

header[data-testid="stHeader"] {
    background: transparent !important;
}

.block-container {
    padding-top: 2.25rem;
    padding-bottom: 3rem;
    max-width: 1180px;
}

hr {
    border-color: var(--hairline) !important;
    margin: 1rem 0 !important;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background-color: var(--surface-muted);
    border-right: 1px solid var(--hairline);
}
section[data-testid="stSidebar"] .block-container {
    padding-top: 1.25rem;
}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {
    padding-top: 0.75rem;
}

.tortu-brand {
    display: block;
    margin-bottom: 1.25rem;
}
.tortu-logo {
    width: 100%;
    height: auto;
    display: block;
    object-fit: contain;
    mix-blend-mode: multiply;
}
.tortu-dot {
    width: 9px;
    height: 9px;
    border-radius: 50%;
    display: inline-block;
}
.tortu-nav-label {
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #9CA3AF;
    margin: 0.5rem 0 0.4rem 0;
}
.sidebar-status {
    font-size: 0.78rem;
    color: var(--ink-muted);
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0.25rem 0.1rem;
}
.sidebar-count {
    font-variant-numeric: tabular-nums;
    font-weight: 600;
    color: var(--ink);
}
.sidebar-count-alert {
    color: #B45309;
    background: #FEF3C7;
    border: 1px solid #FDE68A;
    border-radius: 9999px;
    padding: 0.05rem 0.45rem;
    font-size: 0.72rem;
}

/* Sidebar radio -> clean full-width nav tabs without circle icons */
section[data-testid="stSidebar"] div[role="radiogroup"] {
    display: flex !important;
    flex-direction: column !important;
    gap: 0.25rem !important;
    width: 100% !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label {
    position: relative !important;
    display: flex !important;
    align-items: center !important;
    gap: 0 !important;
    width: 100% !important;
    box-sizing: border-box !important;
    background: transparent !important;
    border: 1px solid transparent !important;
    border-radius: 6px !important;
    padding: 0.48rem 0.75rem !important;
    margin: 0 !important;
    cursor: pointer !important;
    transition: background 0.12s ease, border-color 0.12s ease !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
    background: var(--hairline-soft) !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:not(:has([data-testid="stMarkdownContainer"])):not(:has(p)),
section[data-testid="stSidebar"] div[role="radiogroup"] label > span:not(:has(p)),
section[data-testid="stSidebar"] div[role="radiogroup"] label input[type="radio"],
section[data-testid="stSidebar"] div[role="radiogroup"] label [data-baseweb="radio"] {
    position: absolute !important;
    opacity: 0 !important;
    width: 0 !important;
    height: 0 !important;
    overflow: hidden !important;
    margin: 0 !important;
    padding: 0 !important;
    pointer-events: none !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label svg {
    display: none !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:has(p) {
    margin: 0 !important;
    padding: 0 !important;
    width: 100% !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label p {
    margin: 0 !important;
    font-size: 0.86rem !important;
    color: #374151 !important;
    font-weight: 500 !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
    background: var(--tortu-tint) !important;
    border-color: var(--tortu-border-accent) !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p {
    color: var(--tortu-burgundy) !important;
    font-weight: 600 !important;
}

/* Page header */
.page-title-row {
    display: flex;
    align-items: center;
    gap: 0.65rem;
    margin-bottom: 0.2rem;
}
.page-title {
    font-size: 1.6rem;
    font-weight: 600;
    letter-spacing: -0.02em;
    color: var(--ink);
    margin: 0;
}
.page-subtitle {
    font-size: 0.88rem;
    color: var(--ink-muted);
    margin-bottom: 1.35rem;
}

/* Status pills */
.pill {
    display: inline-block;
    padding: 0.16rem 0.55rem;
    border-radius: 9999px;
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.03em;
    white-space: nowrap;
}
.pill-active     { background: #ECFDF5; color: #059669; border: 1px solid #A7F3D0; }
.pill-mitigating { background: #FEF2F2; color: #DC2626; border: 1px solid #FECACA; }
.pill-approved   { background: #ECFDF5; color: #059669; border: 1px solid #A7F3D0; }
.pill-flagged    { background: #FEF3C7; color: #B45309; border: 1px solid #FDE68A; }
.pill-blocked    { background: #FEF2F2; color: #DC2626; border: 1px solid #FECACA; }
.pill-denied     { background: #F3F4F6; color: #4B5563; border: 1px solid #E5E7EB; }
.pill-cleared    { background: var(--tortu-tint); color: var(--tortu-burgundy); border: 1px solid var(--tortu-border-accent); }

/* Highlighted containers (buttons stay inside the colored card) */
div[data-testid="stVerticalBlockBorderWrapper"]:has(.mitigation-marker) {
    background-color: #FEF2F2 !important;
    border: 1px solid #FCA5A5 !important;
    border-left: 4px solid #DC2626 !important;
    border-radius: 8px !important;
    margin-bottom: 1rem;
}
div[data-testid="stVerticalBlockBorderWrapper"]:has(.pending-marker) {
    background-color: #FFFBEB !important;
    border: 1px solid #F59E0B !important;
    border-left: 4px solid #D97706 !important;
    border-radius: 8px !important;
    margin-bottom: 0.75rem;
}
.mitigation-marker, .pending-marker { display: none; }

.mitigation-text {
    color: #991B1B;
    font-size: 0.86rem;
    line-height: 1.45;
}
.pending-badge {
    display: inline-block;
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    color: #92400E;
    background: #FEF3C7;
    border: 1px solid #FCD34D;
    padding: 0.12rem 0.45rem;
    border-radius: 4px;
    margin-bottom: 0.35rem;
}
.pending-heading {
    font-size: 1rem;
    font-weight: 600;
    color: var(--ink);
    font-variant-numeric: tabular-nums;
}
.pending-meta {
    font-size: 0.82rem;
    color: #78350F;
    margin-top: 0.25rem;
    line-height: 1.45;
}

/* Equal-height metric cards */
.metric-card {
    background: var(--surface);
    border: 1px solid var(--hairline);
    border-radius: 8px;
    padding: 1.15rem 1.25rem;
    min-height: 136px;
    display: flex;
    flex-direction: column;
    box-sizing: border-box;
    margin-bottom: 0.5rem;
}
.metric-label {
    font-size: 0.78rem;
    font-weight: 500;
    color: var(--ink-muted);
    margin-bottom: 0.35rem;
}
.metric-value {
    font-size: 1.65rem;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.02em;
    color: var(--ink);
    line-height: 1.2;
}
.metric-sub {
    font-size: 0.78rem;
    color: var(--ink-muted);
    margin-top: 0.35rem;
    font-variant-numeric: tabular-nums;
}
.metric-meter {
    margin-top: auto;
    padding-top: 0.7rem;
}
.usage-track {
    width: 100%;
    height: 6px;
    background: var(--hairline-soft);
    border-radius: 9999px;
    overflow: hidden;
}
.usage-fill {
    height: 100%;
    border-radius: 9999px;
}
.velocity-ticks {
    display: flex;
    gap: 6px;
}
.tick {
    flex: 1;
    height: 6px;
    border-radius: 9999px;
    background: var(--hairline);
}
.tick-on { background: var(--tortu-burgundy); }
.tick-full { background: #DC2626; }

/* Right summary rail */
.rail-card {
    background: var(--surface);
    border: 1px solid var(--hairline);
    border-radius: 8px;
    padding: 1.1rem 1.2rem;
    margin-bottom: 1rem;
}
.rail-title {
    font-size: 0.85rem;
    font-weight: 600;
    color: var(--ink);
    margin-bottom: 0.7rem;
}
.rail-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0.44rem 0;
    border-bottom: 1px solid var(--hairline-soft);
    font-size: 0.82rem;
}
.rail-row:last-child { border-bottom: none; }
.rail-key { color: var(--ink-muted); }
.rail-val { color: var(--ink); font-weight: 500; font-variant-numeric: tabular-nums; }
.rail-active { color: #059669; font-weight: 600; }
.rail-mitigating { color: #DC2626; font-weight: 600; }
.vendor-tag {
    display: inline-block;
    background: var(--hairline-soft);
    border: 1px solid var(--hairline);
    color: #374151;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    padding: 0.2rem 0.5rem;
    border-radius: 4px;
    margin: 0.2rem 0.25rem 0.2rem 0;
}

/* Section headers & empty state */
.section-title {
    font-size: 0.92rem;
    font-weight: 600;
    color: var(--ink);
    margin: 1.35rem 0 0.65rem 0;
}
.table-meta {
    font-size: 0.76rem;
    color: var(--ink-muted);
    margin: 0.35rem 0 0.45rem 0;
    font-variant-numeric: tabular-nums;
}
.empty-card {
    background: var(--surface-muted);
    border: 1px dashed #D1D5DB;
    border-radius: 8px;
    padding: 0.95rem 1.15rem;
    color: var(--ink-muted);
    font-size: 0.85rem;
}

/* Full-width wrapped HTML tables (horizontal hairlines only, no bottom gap) */
div[data-testid="stMarkdownContainer"] .tortu-table-wrap {
    width: 100%;
    border: 1px solid var(--hairline);
    border-radius: 8px;
    overflow: hidden;
    background: var(--surface);
    margin: 0.25rem 0 0 0 !important;
    padding: 0 !important;
}
div[data-testid="stMarkdownContainer"] table.tortu-table {
    width: 100% !important;
    border-collapse: collapse !important;
    border-spacing: 0 !important;
    table-layout: fixed !important;
    font-size: 0.83rem !important;
    margin: 0 !important;
    border: none !important;
}
div[data-testid="stMarkdownContainer"] table.tortu-table thead,
div[data-testid="stMarkdownContainer"] table.tortu-table tbody,
div[data-testid="stMarkdownContainer"] table.tortu-table tr {
    border: none !important;
}
div[data-testid="stMarkdownContainer"] table.tortu-table th {
    text-align: left !important;
    padding: 0.65rem 0.85rem !important;
    font-size: 0.7rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.04em !important;
    text-transform: uppercase !important;
    color: var(--ink-muted) !important;
    background: var(--surface-muted) !important;
    border-top: none !important;
    border-left: none !important;
    border-right: none !important;
    border-bottom: 1px solid var(--hairline) !important;
}
div[data-testid="stMarkdownContainer"] table.tortu-table td {
    padding: 0.72rem 0.85rem !important;
    border-top: none !important;
    border-left: none !important;
    border-right: none !important;
    border-bottom: 1px solid var(--hairline-soft) !important;
    color: var(--ink) !important;
    vertical-align: top !important;
    word-wrap: break-word !important;
    overflow-wrap: break-word !important;
    background: transparent !important;
}
div[data-testid="stMarkdownContainer"] table.tortu-table tbody tr:last-child td {
    border-bottom: none !important;
}
div[data-testid="stMarkdownContainer"] table.tortu-table tbody tr:hover td {
    background: var(--surface-muted) !important;
}
div[data-testid="stMarkdownContainer"] table.tortu-table th.num-right,
div[data-testid="stMarkdownContainer"] table.tortu-table td.num-right {
    text-align: right !important;
    font-variant-numeric: tabular-nums !important;
}
.mono {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.77rem;
    color: #4B5563;
}
.hash-cell {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.76rem;
    color: #4B5563;
    cursor: help;
}

/* Segmented controls (Tortu burgundy active state) */
[data-testid="stBaseButton-segmented_controlActive"],
button[kind="segmented_controlActive"],
button[data-baseweb="button"][aria-pressed="true"],
div[data-testid="stSegmentedControl"] button[aria-checked="true"],
div[data-testid="stSegmentedControl"] button[aria-pressed="true"] {
    background-color: var(--tortu-tint) !important;
    color: var(--tortu-burgundy) !important;
    border-color: var(--tortu-burgundy) !important;
}
[data-testid="stBaseButton-segmented_controlActive"] p,
button[kind="segmented_controlActive"] p,
div[data-testid="stSegmentedControl"] button[aria-checked="true"] p,
div[data-testid="stSegmentedControl"] button[aria-pressed="true"] p {
    color: var(--tortu-burgundy) !important;
    font-weight: 600 !important;
}
[data-testid="stBaseButton-segmented_control"]:hover,
button[kind="segmented_control"]:hover {
    color: var(--tortu-burgundy) !important;
    background-color: var(--tortu-tint) !important;
}

/* Buttons */
.stButton > button {
    background-color: var(--surface);
    color: var(--ink);
    border: 1px solid #D1D5DB;
    border-radius: 6px;
    font-size: 0.82rem;
    font-weight: 500;
    padding: 0.42rem 0.9rem;
    transition: background-color 0.12s ease, border-color 0.12s ease;
}
.stButton > button:hover {
    background-color: var(--hairline-soft);
    border-color: #9CA3AF;
    color: var(--ink);
}
.stButton > button:focus-visible {
    outline: 2px solid var(--tortu-border-accent) !important;
    outline-offset: 1px !important;
}
.stButton > button[kind="primary"] {
    background-color: var(--tortu-burgundy) !important;
    color: #FFFFFF !important;
    border: 1px solid var(--tortu-burgundy) !important;
}
.stButton > button[kind="primary"]:hover {
    background-color: var(--tortu-burgundy-dark) !important;
    border-color: var(--tortu-burgundy-dark) !important;
    color: #FFFFFF !important;
}

/* Alert banners */
[data-testid="stAlert"] {
    border-radius: 8px !important;
    font-size: 0.85rem !important;
}
</style>
    """,
    unsafe_allow_html=True,
)


def decision_pill(decision: str) -> str:
    d = str(decision or "").upper()
    cls = {
        "APPROVED": "pill-approved",
        "FLAGGED": "pill-flagged",
        "BLOCKED": "pill-blocked",
        "DENIED": "pill-denied",
        "CLEARED": "pill-cleared",
    }.get(d, "pill-denied")
    return f'<span class="pill {cls}">{html.escape(d)}</span>'


def format_time(ts: str) -> str:
    if not ts:
        return "-"
    return ts[11:19] if len(ts) >= 19 else ts


def build_audit_table(rows: list[dict]) -> str:
    rows_html = []
    for r in rows:
        full_hash = str(r.get("entry_hash") or "")
        rows_html.append(
            f'<tr>'
            f'<td class="mono">{html.escape(str(r["id"]))}</td>'
            f'<td class="mono">{html.escape(format_time(r.get("timestamp", "")))}</td>'
            f'<td>{decision_pill(r.get("decision", ""))}</td>'
            f'<td>{html.escape(str(r.get("reason") or ""))}</td>'
            f'<td class="hash-cell" title="{html.escape(full_hash)}">{html.escape(full_hash[:12])}</td>'
            f'</tr>'
        )
    return (
        '<div class="tortu-table-wrap">'
        '<table class="tortu-table">'
        '<thead><tr>'
        '<th style="width:6%;">ID</th>'
        '<th style="width:13%;">Time (UTC)</th>'
        '<th style="width:14%;">Decision</th>'
        '<th style="width:52%;">Reason</th>'
        '<th style="width:15%;">SHA-256</th>'
        '</tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody>'
        '</table></div>'
    )


# Load policy & live state
policies = policy_engine.load_policies()
db.init_db(initial_balance=policies["account"]["initial_balance"])

state = db.get_account_state()
stats = db.get_recent_spend_stats()
limits = policies["limits"]
allowlist = policies["allowlist"]["beneficiaries"]
is_mitigating = bool(state["circuit_breaker_tripped"])
pending = db.list_pending_approvals()
blocked_today = count_blocked_today()

# Sidebar Navigation
with st.sidebar:
    logo_uri = get_logo_data_uri(LOGO_PATH)
    if logo_uri:
        st.markdown(
            f'<div class="tortu-brand"><img src="{logo_uri}" alt="Tortu" class="tortu-logo" /></div>',
            unsafe_allow_html=True,
        )
    else:
        dot_color = "#DC2626" if is_mitigating else "#059669"
        st.markdown(
            f'<div class="tortu-brand" style="display:flex;align-items:center;gap:0.5rem;font-size:1.15rem;font-weight:600;color:#111827;"><span class="tortu-dot" style="background:{dot_color};"></span><span>Tortu</span></div>',
            unsafe_allow_html=True,
        )

    st.markdown('<div class="tortu-nav-label">Navigation</div>', unsafe_allow_html=True)
    page = st.radio(
        "Navigation",
        options=["Overview", "Audit & Ledger"],
        label_visibility="collapsed",
    )

    st.divider()
    if st.button("Refresh Data", use_container_width=True):
        st.rerun()

    count_cls = "sidebar-count sidebar-count-alert" if pending else "sidebar-count"
    state_label = "MITIGATING" if is_mitigating else "ACTIVE"
    state_cls = "rail-mitigating" if is_mitigating else "rail-active"
    st.markdown(
        f'<div class="sidebar-status"><span>Pending review</span><span class="{count_cls}">{len(pending)}</span></div>'
        f'<div class="sidebar-status"><span>Firewall state</span><span class="{state_cls}">{state_label}</span></div>',
        unsafe_allow_html=True,
    )


# ==============================================================================
# PAGE 1: OVERVIEW
# ==============================================================================
if page == "Overview":
    pill_html = (
        '<span class="pill pill-mitigating">MITIGATING</span>'
        if is_mitigating
        else '<span class="pill pill-active">ACTIVE</span>'
    )
    st.markdown(
        f'<div class="page-title-row"><h1 class="page-title">Overview</h1>{pill_html}</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="page-subtitle">Real-time spending limits, enforcement state, and transfers awaiting manual review.</div>',
        unsafe_allow_html=True,
    )

    main_col, rail_col = st.columns([2.6, 1], gap="large")

    with main_col:
        # Mitigation banner with Clear Mitigation button inside the box
        if is_mitigating:
            with st.container(border=True):
                st.markdown('<div class="mitigation-marker"></div>', unsafe_allow_html=True)
                b_left, b_right = st.columns([3.2, 1.1], vertical_alignment="center")
                with b_left:
                    st.markdown(
                        '<div class="mitigation-text"><strong>Mitigation Active.</strong> Automated agent transfers are frozen following repeated policy violations. Manual override is required to resume normal enforcement.</div>',
                        unsafe_allow_html=True,
                    )
                with b_right:
                    if st.button("Clear Mitigation", type="primary", use_container_width=True):
                        db.reset_circuit_breaker()
                        st.rerun()

        # Equal-height metric cards
        daily_pct = min(100, int((stats["daily_spend"] / max(limits["max_daily_spend"], 1)) * 100))
        bar_color = "#DC2626" if daily_pct >= 100 else ("#D97706" if daily_pct >= 80 else "#6D1B2D")
        rate_cap = limits["max_txns_per_5_min"]
        rate_full = stats["txns_last_5_min"] >= rate_cap
        ticks_html = "".join(
            f'<div class="tick {"tick-full" if rate_full else "tick-on" if i < stats["txns_last_5_min"] else ""}"></div>'
            for i in range(rate_cap)
        )

        m1, m2, m3 = st.columns(3)
        with m1:
            st.markdown(
                f'<div class="metric-card">'
                f'<div class="metric-label">Available Balance</div>'
                f'<div class="metric-value">${state["balance"]:,.2f}</div>'
                f'<div class="metric-sub">USD Operating Account</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        with m2:
            st.markdown(
                f'<div class="metric-card">'
                f'<div class="metric-label">Daily Spend</div>'
                f'<div class="metric-value">${stats["daily_spend"]:,.2f}</div>'
                f'<div class="metric-sub">Limit: ${limits["max_daily_spend"]:,.2f} ({daily_pct}%)</div>'
                f'<div class="metric-meter"><div class="usage-track"><div class="usage-fill" style="width:{daily_pct}%;background:{bar_color};"></div></div></div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        with m3:
            st.markdown(
                f'<div class="metric-card">'
                f'<div class="metric-label">5-Min Rate Limit</div>'
                f'<div class="metric-value">{stats["txns_last_5_min"]} / {rate_cap}</div>'
                f'<div class="metric-sub">Max {rate_cap} every 5 min</div>'
                f'<div class="metric-meter"><div class="velocity-ticks">{ticks_html}</div></div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        # Pending Human Approval
        st.markdown('<div class="section-title">Pending Human Approval</div>', unsafe_allow_html=True)

        if not pending:
            st.markdown(
                '<div class="empty-card">No flagged transactions awaiting manual review.</div>',
                unsafe_allow_html=True,
            )
        else:
            for item in pending:
                with st.container(border=True):
                    st.markdown('<div class="pending-marker"></div>', unsafe_allow_html=True)
                    p_info, p_actions = st.columns([3.2, 1.1], vertical_alignment="center")
                    with p_info:
                        st.markdown(
                            f'<div class="pending-badge">Review Required &middot; #{item["id"]}</div>'
                            f'<div class="pending-heading">${item["amount"]:,.2f} &rarr; {html.escape(str(item["beneficiary"]).strip().upper())}</div>'
                            f'<div class="pending-meta">'
                            f'<strong>{html.escape(str(item["category"]))}</strong> &middot; {html.escape(str(item["justification"]))}<br/>'
                            f'{html.escape(str(item["reason"]))}'
                            f'</div>',
                            unsafe_allow_html=True,
                        )
                    with p_actions:
                        if st.button("Approve", key=f"app_{item['id']}", type="primary", use_container_width=True):
                            db.resolve_pending_approval(item["id"], approve=True)
                            st.rerun()
                        if st.button("Deny", key=f"den_{item['id']}", use_container_width=True):
                            db.resolve_pending_approval(item["id"], approve=False)
                            st.rerun()

        # Recent Activity preview
        st.markdown('<div class="section-title">Recent Activity</div>', unsafe_allow_html=True)
        recent_logs = db.get_audit_entries(limit=5)
        if not recent_logs:
            st.markdown('<div class="empty-card">No audit entries recorded yet.</div>', unsafe_allow_html=True)
        else:
            st.markdown(build_audit_table(recent_logs), unsafe_allow_html=True)

    # Right Summary Rail
    with rail_col:
        state_val_cls = "rail-val rail-mitigating" if is_mitigating else "rail-val rail-active"
        freeze_cap = policies["circuit_breaker"]["trip_on_consecutive_blocks"]
        st.markdown(
            f'<div class="rail-card">'
            f'<div class="rail-title">Enforcement Policy</div>'
            f'<div class="rail-row"><span class="rail-key">State</span><span class="{state_val_cls}">{"MITIGATING" if is_mitigating else "ACTIVE"}</span></div>'
            f'<div class="rail-row"><span class="rail-key">Blocked today</span><span class="rail-val">{blocked_today}</span></div>'
            f'<div class="rail-row"><span class="rail-key">Autonomous limit</span><span class="rail-val">${limits["require_approval_above"]:,.2f}</span></div>'
            f'<div class="rail-row"><span class="rail-key">Hard transfer cap</span><span class="rail-val">${limits["max_single_transaction"]:,.2f}</span></div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        tags_html = "".join(f'<span class="vendor-tag">{html.escape(str(v))}</span>' for v in allowlist)
        st.markdown(
            f'<div class="rail-card">'
            f'<div class="rail-title">Allowlisted Vendors</div>'
            f'<div style="font-size:0.78rem;color:#6B7280;margin-bottom:0.5rem;">Default-deny mode. All other beneficiaries are automatically blocked.</div>'
            f'<div>{tags_html}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )


# ==============================================================================
# PAGE 2: AUDIT & LEDGER
# ==============================================================================
else:
    h_left, h_right = st.columns([3.5, 1], vertical_alignment="center")
    with h_left:
        st.markdown('<h1 class="page-title">Audit &amp; Ledger</h1>', unsafe_allow_html=True)
        st.markdown(
            '<div class="page-subtitle">Full-width decision history, account ledger, and SHA-256 chain verification.</div>',
            unsafe_allow_html=True,
        )
    with h_right:
        verify_clicked = st.button("Verify Audit Chain", type="primary", use_container_width=True)

    if verify_clicked:
        ok, msg = db.verify_audit_chain()
        if ok:
            st.success(msg)
        else:
            st.error(msg)

    view = (
        st.segmented_control(
            "View",
            options=["Audit Log", "Approved Ledger"],
            default="Audit Log",
            label_visibility="collapsed",
        )
        or "Audit Log"
    )

    if view == "Audit Log":
        decision_filter = (
            st.segmented_control(
                "Filter by decision",
                options=["All", "APPROVED", "FLAGGED", "BLOCKED", "DENIED", "CLEARED"],
                default="All",
                label_visibility="collapsed",
            )
            or "All"
        )
        all_logs = db.get_audit_entries(limit=50)
        logs = all_logs if decision_filter == "All" else [r for r in all_logs if r["decision"] == decision_filter]

        if not logs:
            st.markdown('<div class="empty-card">No audit entries match this filter.</div>', unsafe_allow_html=True)
        else:
            st.markdown(build_audit_table(logs), unsafe_allow_html=True)

    else:
        txns = db.get_recent_transactions(limit=50)
        st.markdown(
            f'<div class="table-meta">Showing {len(txns)} finalized ledger entries</div>',
            unsafe_allow_html=True,
        )
        if not txns:
            st.markdown('<div class="empty-card">No approved transactions recorded yet.</div>', unsafe_allow_html=True)
        else:
            rows_html = []
            for t in txns:
                vendor = str(t.get("beneficiary") or "").strip().upper()
                rows_html.append(
                    f'<tr>'
                    f'<td class="mono">{html.escape(str(t["id"]))}</td>'
                    f'<td class="mono">{html.escape(format_time(t.get("timestamp", "")))}</td>'
                    f'<td class="mono" style="color:#111827;font-weight:500;">{html.escape(vendor)}</td>'
                    f'<td>{html.escape(str(t.get("category") or ""))}</td>'
                    f'<td>{html.escape(str(t.get("justification") or ""))}</td>'
                    f'<td class="num-right" style="font-weight:600;">${t["amount"]:,.2f}</td>'
                    f'</tr>'
                )
            table_html = (
                '<div class="tortu-table-wrap">'
                '<table class="tortu-table">'
                '<thead><tr>'
                '<th style="width:6%;">ID</th>'
                '<th style="width:12%;">Time (UTC)</th>'
                '<th style="width:17%;">Beneficiary</th>'
                '<th style="width:13%;">Category</th>'
                '<th style="width:38%;">Justification</th>'
                '<th class="num-right" style="width:14%;">Amount</th>'
                '</tr></thead>'
                f'<tbody>{"".join(rows_html)}</tbody>'
                '</table></div>'
            )
            st.markdown(table_html, unsafe_allow_html=True)
