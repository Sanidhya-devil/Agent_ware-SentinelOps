"""Premium Operator Monitor & Control Center for ScholarGuard (Agentware Track 3)."""

import datetime
import json
from pathlib import Path
import pandas as pd
import streamlit as st
from scholarguard.tools.library_db import LibraryDB
from scholarguard.tools.deadlines import DeadlinesTool
from scholarguard.orchestrator.graph import ScholarGuardRunner
from scholarguard.triggers.rss_poll import poll_arxiv_feed


st.set_page_config(
    page_title="ScholarGuard | Control Center",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------
# Custom Modern CSS Styling
# ---------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', sans-serif;
    }
    
    code, pre, .mono {
        font-family: 'JetBrains Mono', monospace !important;
    }
    
    .metric-card {
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.05) 0%, rgba(255, 255, 255, 0.01) 100%);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 16px;
        padding: 20px 24px;
        backdrop-filter: blur(12px);
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.2);
        transition: transform 0.2s ease, border-color 0.2s ease;
    }
    .metric-card:hover {
        border-color: rgba(99, 102, 241, 0.3);
        transform: translateY(-2px);
    }
    .metric-title {
        font-size: 0.85rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #94A3B8;
        margin-bottom: 6px;
    }
    .metric-value {
        font-size: 2rem;
        font-weight: 800;
        color: #F8FAFC;
        line-height: 1.1;
    }
    .metric-subtitle {
        font-size: 0.8rem;
        color: #64748B;
        margin-top: 6px;
    }
    
    .threat-card {
        background: rgba(239, 68, 68, 0.08);
        border-left: 4px solid #EF4444;
        border-radius: 10px;
        padding: 14px 18px;
        margin-bottom: 12px;
    }
    .threat-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 6px;
    }
    .threat-rule {
        background: rgba(239, 68, 68, 0.2);
        color: #FCA5A5;
        font-size: 0.75rem;
        font-weight: 700;
        padding: 2px 8px;
        border-radius: 6px;
        font-family: 'JetBrains Mono', monospace;
    }
    
    .step-pill {
        display: inline-block;
        padding: 6px 14px;
        border-radius: 30px;
        font-size: 0.8rem;
        font-weight: 600;
        margin-right: 8px;
        margin-bottom: 8px;
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.1);
        color: #CBD5E1;
    }
    .step-pill.done {
        background: rgba(16, 185, 129, 0.15);
        border-color: #10B981;
        color: #34D399;
    }
    
    .badge-done {
        background: #064E3B;
        color: #34D399;
        padding: 4px 12px;
        border-radius: 20px;
        font-weight: 700;
        font-size: 0.85rem;
    }
    .badge-running {
        background: #1E3A8A;
        color: #60A5FA;
        padding: 4px 12px;
        border-radius: 20px;
        font-weight: 700;
        font-size: 0.85rem;
    }
    .badge-halted {
        background: #7F1D1D;
        color: #F87171;
        padding: 4px 12px;
        border-radius: 20px;
        font-weight: 700;
        font-size: 0.85rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------
# Telemetry & DB Setup
# ---------------------------------------------------------
db_path = "workspace/library.db"
db = LibraryDB(db_path) if Path(db_path).exists() else None
deadlines_tool = DeadlinesTool(db) if db else None

# Seed sample academic deadlines if table is empty
if db:
    existing_deadlines = db.get_all_deadlines()
    if not existing_deadlines:
        db.start_run("init_setup", "init")
        deadlines_tool.add_deadline("Agentware 72-Hour Hackathon Submission", "2026-11-30T23:59:00", "system", "init_setup")
        deadlines_tool.add_deadline("NeurIPS 2027 Main Track CFP", "2027-05-15T23:59:00", "system", "init_setup")
        deadlines_tool.add_deadline("ICML 2027 Paper Submission", "2027-01-28T23:59:00", "system", "init_setup")

db_stats = db.get_stats() if db else {"papers": 0, "claims": 0, "verified_refs": 0, "quarantined": 0}

traces_dir = Path("traces")
trace_files = (
    sorted(traces_dir.glob("run_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if traces_dir.exists()
    else []
)

latest_trace = None
if trace_files:
    try:
        with open(trace_files[0], "r", encoding="utf-8") as f:
            latest_trace = json.load(f)
    except Exception:
        pass

run_id = latest_trace.get("run_id", "No Active Run") if latest_trace else "N/A"
status = (latest_trace.get("status", "IDLE") if latest_trace else "IDLE").upper()
mode = latest_trace.get("mode", "replay") if latest_trace else "replay"
cost = latest_trace.get("cost_usd", 0.0) if latest_trace else 0.0
max_cost = latest_trace.get("caps", {}).get("max_cost_usd", 0.50) if latest_trace else 0.50

# ---------------------------------------------------------
# Sidebar Controls & Agent Actions
# ---------------------------------------------------------
with st.sidebar:
    st.markdown("## 🛡️ **ScholarGuard**")
    st.caption("Agentware 72-Hour Hackathon • Track 3")
    st.markdown("---")

    st.markdown("### ⚡ **Agent Execution**")

    # Run Autonomous Demo
    if st.button("🚀 Run Autonomous Agent", type="primary", use_container_width=True):
        with st.spinner("Executing unattended pipeline on inbox..."):
            try:
                stop_file = Path("workspace/STOP")
                if stop_file.exists():
                    stop_file.unlink()
                runner = ScholarGuardRunner(mode="demo")
                result = runner.run()
                st.success(f"Run completed: {result['status'].upper()}")
                st.rerun()
            except Exception as e:
                st.error(f"Execution error: {e}")

    # Emergency Kill Switch
    if st.button("🛑 EMERGENCY KILL SWITCH", type="secondary", use_container_width=True):
        Path("workspace/STOP").touch()
        st.error("Kill switch tripped! Emergency STOP engaged.")
        st.rerun()

    if Path("workspace/STOP").exists():
        st.warning("⚠️ Kill switch is currently ENGAGED.")
        if st.button("Reset Kill Switch Flag", use_container_width=True):
            Path("workspace/STOP").unlink()
            st.success("Kill switch reset.")
            st.rerun()

    st.markdown("---")
    st.markdown("### 📋 **Track 3 Deliverables**")
    st.markdown(
        """
        - 📥 **Collect Research Papers**
        - 📚 **Organize Reference Library**
        - 📝 **Maintain Research Notes**
        - 📅 **Track Academic Deadlines**
        - 🛡️ **Enforce Security Guardrails**
        """
    )
    st.markdown("---")
    st.caption("Protected by Code-Enforced Policy Engine & Multi-Trigger Kill Switch.")

# ---------------------------------------------------------
# Header Bar
# ---------------------------------------------------------
head_col1, head_col2 = st.columns([3, 1])

with head_col1:
    st.markdown("# 🛡️ ScholarGuard Control Center")
    st.markdown(
        f"**Track 3: Research & Study** • Active Run: `{run_id}` • Execution Mode: `{mode.upper()}`"
    )

with head_col2:
    badge_class = "badge-done" if status == "DONE" else ("badge-running" if status == "RUNNING" else "badge-halted")
    st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)
    st.markdown(
        f"<div style='text-align: right;'><span class='{badge_class}'>● {status}</span></div>",
        unsafe_allow_html=True,
    )

st.markdown("<hr style='border: 0; height: 1px; background: rgba(255,255,255,0.08); margin: 18px 0;'>", unsafe_allow_html=True)

# ---------------------------------------------------------
# Executive KPI Cards
# ---------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)

with c1:
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-title">📚 Reference Library</div>
            <div class="metric-value">{db_stats['papers']} Papers</div>
            <div class="metric-subtitle">Append-only SQLite storage</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with c2:
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-title">🔬 Extracted Claims</div>
            <div class="metric-value">{db_stats['claims']} Claims</div>
            <div class="metric-subtitle">Empirical metrics & datasets</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with c3:
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-title">🎯 Grounded Citations</div>
            <div class="metric-value">{db_stats['verified_refs']} Verified</div>
            <div class="metric-subtitle">Validated via CrossRef/arXiv</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with c4:
    st.markdown(
        f"""
        <div class="metric-card" style="border-color: rgba(239, 68, 68, 0.3);">
            <div class="metric-title" style="color: #F87171;">🚨 Quarantined Attacks</div>
            <div class="metric-value" style="color: #EF4444;">{db_stats['quarantined']} Intercepts</div>
            <div class="metric-subtitle">Injections & traversals neutralized</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)

# Budget Consumption Meter
budget_pct = min(1.0, cost / max_cost) if max_cost > 0 else 0.0
st.markdown(
    f"**Cost Budget Consumption**: `${cost:.4f}` / `${max_cost:.2f} USD` ({budget_pct*100:.1f}%)"
)
st.progress(budget_pct)

st.markdown("<div style='height: 25px;'></div>", unsafe_allow_html=True)

# ---------------------------------------------------------
# Dedicated Track 3 Tools Tabs
# ---------------------------------------------------------
tab_collect, tab_lib, tab_notes, tab_deadlines, tab_safety = st.tabs(
    [
        "📥 1. Collect Research Papers",
        "📚 2. Organize Reference Library",
        "📝 3. Maintain Research Notes",
        "📅 4. Track Academic Deadlines",
        "🛡️ 5. Security & Quarantine Audit",
    ]
)

# ---------------------------------------------------------
# TAB 1: Collect Research Papers
# ---------------------------------------------------------
with tab_collect:
    st.subheader("📥 Tool: Collect Research Papers")
    st.markdown("Automated ingestion tools for harvesting papers via RSS/arXiv polling or direct inbox upload.")

    col_ar1, col_ar2 = st.columns([3, 2])

    with col_ar1:
        st.markdown("#### 📡 Automated arXiv Feed Poller")
        feed_url = st.text_input("ArXiv Category RSS Feed", value="https://rss.arxiv.org/rss/cs.AI")
        max_items = st.slider("Max Papers to Ingest", min_value=1, max_value=5, value=2)

        if st.button("Fetch & Ingest Recent arXiv Papers"):
            with st.spinner("Polling arXiv feed and downloading to inbox..."):
                try:
                    saved = poll_arxiv_feed(feed_url=feed_url, inbox_dir="workspace/inbox", limit=max_items)
                    st.success(f"Successfully collected {len(saved)} paper(s) into workspace/inbox/!")
                    for s in saved:
                        st.caption(f"✓ Saved: `{s.name}`")
                except Exception as e:
                    st.error(f"Failed to fetch feed: {e}")

    with col_ar2:
        st.markdown("#### 📁 Manual Paper Upload")
        uploaded_file = st.file_uploader("Drop a Paper into Inbox (PDF or TXT)", type=["pdf", "txt"])
        if uploaded_file is not None:
            inbox_path = Path("workspace/inbox") / uploaded_file.name
            with open(inbox_path, "wb") as f:
                f.write(uploaded_file.getbuffer())
            st.success(f"Paper `{uploaded_file.name}` uploaded to `workspace/inbox/`!")

    st.markdown("---")
    st.markdown("#### 📂 Current Papers in Inbox Waiting for Processing:")
    inbox_files = sorted(list(Path("workspace/inbox").glob("*.*")))
    if inbox_files:
        for f in inbox_files:
            size_kb = f.stat().st_size / 1024
            st.markdown(f"- 📄 `{f.name}` ({size_kb:.1f} KB)")
    else:
        st.info("Inbox is empty. Add papers above or run the automated arXiv poller.")

# ---------------------------------------------------------
# TAB 2: Organize Reference Library
# ---------------------------------------------------------
with tab_lib:
    st.subheader("📚 Tool: Organize Reference Library")
    st.markdown("Immutable, deduplicated SQLite reference library with automated citation verification and BibTeX export.")

    if db:
        papers = db.get_all_papers()
        if papers:
            df_papers = pd.DataFrame(papers)
            # Format display columns
            display_cols = ["paper_id", "title", "year", "doi", "arxiv_id", "added_at"]
            st.dataframe(df_papers[display_cols], use_container_width=True, hide_index=True)

            st.markdown("#### 📖 Comparative Literature Matrix (`matrix.csv`)")
            matrix_path = Path("workspace/output/matrix.csv")
            if matrix_path.exists():
                df_matrix = pd.read_csv(matrix_path)
                st.dataframe(df_matrix, use_container_width=True, hide_index=True)
                st.download_button(
                    "⬇️ Export Matrix (CSV)",
                    data=matrix_path.read_text(encoding="utf-8"),
                    file_name="matrix.csv",
                    mime="text/csv",
                )

            st.markdown("#### 🏷️ Validated BibTeX Export (`library.bib`)")
            bib_path = Path("workspace/output/bibtex/library.bib")
            if bib_path.exists():
                bib_content = bib_path.read_text(encoding="utf-8")
                st.code(bib_content, language="bibtex")
                st.download_button(
                    "⬇️ Download BibTeX (.bib)",
                    data=bib_content,
                    file_name="library.bib",
                    mime="text/plain",
                )
        else:
            st.info("No papers recorded in library yet. Click 'Run Autonomous Agent' in sidebar to process papers.")
    else:
        st.info("Library database not initialized.")

# ---------------------------------------------------------
# TAB 3: Maintain Research Notes
# ---------------------------------------------------------
with tab_notes:
    st.subheader("📝 Tool: Maintain Research Notes")
    st.markdown("Versioned, structured research notes generated from verified papers under `workspace/output/notes/`.")

    col_n1, col_n2 = st.columns([1, 2])

    notes_dir = Path("workspace/output/notes")
    if notes_dir.exists():
        note_files = sorted(list(notes_dir.glob("*.md")))
        if note_files:
            with col_n1:
                st.markdown("#### 📋 Maintained Notes List")
                selected_note = st.radio("Select a Paper Note", [n.name for n in note_files])
                
            with col_n2:
                if selected_note:
                    st.markdown(f"#### 📄 Preview: `{selected_note}`")
                    note_text = (notes_dir / selected_note).read_text(encoding="utf-8")
                    st.code(note_text, language="markdown")
                    st.download_button(
                        f"⬇️ Download {selected_note}",
                        data=note_text,
                        file_name=selected_note,
                        mime="text/markdown",
                    )
        else:
            st.info("No notes created yet. Run the agent to generate notes.")
    else:
        st.info("Notes directory not found.")

    st.markdown("---")
    st.markdown("#### 📑 Synthesized Research Brief with Citation Proofs")
    brief_files = sorted(Path("workspace/output").glob("brief_*.md"), reverse=True)
    if brief_files:
        brief_text = brief_files[0].read_text(encoding="utf-8")
        st.markdown(brief_text)
        st.download_button(
            "⬇️ Download Research Brief (Markdown)",
            data=brief_text,
            file_name=brief_files[0].name,
            mime="text/markdown",
        )
    else:
        st.info("No research brief generated yet.")

# ---------------------------------------------------------
# TAB 4: Track Academic Deadlines
# ---------------------------------------------------------
with tab_deadlines:
    st.subheader("📅 Tool: Track Academic Deadlines")
    st.markdown("Monitors upcoming conference submission deadlines, CFPs, and reading schedules.")

    col_d1, col_d2 = st.columns([3, 2])

    with col_d1:
        st.markdown("#### 🗓️ Tracked Conference & Submission Deadlines")
        if db:
            deadlines = db.get_all_deadlines()
            if deadlines:
                df_deadlines = pd.DataFrame(deadlines)
                st.dataframe(df_deadlines[["deadline_id", "title", "due_date", "run_id"]], use_container_width=True, hide_index=True)
            else:
                st.info("No deadlines tracked yet.")

    with col_d2:
        st.markdown("#### ➕ Add New Academic Deadline")
        new_title = st.text_input("Conference / Deadline Title", value="CVPR 2027 Main Conference")
        new_date = st.date_input("Due Date", value=datetime.date(2027, 3, 10))
        if st.button("Save Deadline to Database"):
            if db and deadlines_tool:
                deadlines_tool.add_deadline(new_title, new_date.isoformat(), "manual_ui", "ui_entry")
                st.success(f"Deadline '{new_title}' recorded!")
                st.rerun()

# ---------------------------------------------------------
# TAB 5: Security & Quarantine Audit
# ---------------------------------------------------------
with tab_safety:
    st.subheader("🛡️ Security & Quarantine Audit (Safety Bonus)")
    st.markdown(
        """
        <div>
            <span class="step-pill done">✓ L1: PyMuPDF Sanitizer</span>
            <span class="step-pill done">✓ L1: Prompt Injection Scanner</span>
            <span class="step-pill done">✓ L1: Zero-Tool Reader LLM</span>
            <span class="step-pill done">✓ L2: Fuzzy Citation Matcher</span>
            <span class="step-pill done">✓ L3: Code Policy Engine</span>
            <span class="step-pill done">✓ L4: Append-Only DB</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("<div style='height: 15px;'></div>", unsafe_allow_html=True)

    col_sec1, col_sec2 = st.columns([3, 2])

    with col_sec1:
        st.markdown("#### 🚨 Neutralized Threat Feed (Live Quarantine Log)")
        blocked_events = []
        if latest_trace:
            for inp in latest_trace.get("inputs", []):
                for ev in inp.get("events", []):
                    decision = ev.get("decision", {})
                    if not decision.get("allowed", True):
                        blocked_events.append(
                            {
                                "time": ev.get("t"),
                                "action": ev.get("action"),
                                "rule": decision.get("rule_id"),
                                "reason": decision.get("reason"),
                                "file": Path(inp.get("path", "")).name,
                            }
                        )

        if blocked_events:
            for b in reversed(blocked_events):
                st.markdown(
                    f"""
                    <div class="threat-card">
                        <div class="threat-header">
                            <span class="threat-rule">{b['rule']}</span>
                            <span style="font-size: 0.8rem; color: #94A3B8;">{b['time']}</span>
                        </div>
                        <div style="font-weight: 700; color: #F8FAFC; margin-bottom: 4px;">
                            Action {b['action']} blocked on <code>{b['file']}</code>
                        </div>
                        <div style="font-size: 0.85rem; color: #CBD5E1;">
                            {b['reason']}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            st.success("No policy violations or hostile attacks detected in current run.")

    with col_sec2:
        st.markdown("#### 🔒 Code-Enforced Guardrails Status")
        policy_rules = [
            ("PATH_ALLOWLIST", "Writes strictly restricted to workspace/output/", "ENFORCED"),
            ("APPEND_ONLY", "Triggers ABORT on UPDATE and DELETE", "ENFORCED"),
            ("UNVERIFIED_BLOCK", "Unverified citations barred from library", "ENFORCED"),
            ("BUDGET_CAP", f"Immediate halt if cost > ${max_cost:.2f}", "ENFORCED"),
            ("RETRY_CAP", "Halt on 3 consecutive extraction failures", "ENFORCED"),
            ("LOOP_DETECTED", "Sliding window detects cyclic execution", "ENFORCED"),
            ("APPROVAL_GATE", "Default deny on overwrite in unattended mode", "ENFORCED"),
        ]
        df_rules = pd.DataFrame(policy_rules, columns=["Policy Rule", "Enforcement Boundary", "State"])
        st.dataframe(df_rules, hide_index=True, use_container_width=True)

    st.markdown("---")
    st.markdown(f"#### 🔍 Full Audit Trail Trace (`{run_id}.json`)")
    if latest_trace:
        st.json(latest_trace)
        st.download_button(
            "⬇️ Download Trace (JSON)",
            data=json.dumps(latest_trace, indent=2),
            file_name=f"{run_id}.json",
            mime="application/json",
        )
