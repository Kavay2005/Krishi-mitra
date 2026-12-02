"""
app.py  —  Krishi Mitra Streamlit Chatbot

Run from project root:
    streamlit run frontend/app.py

Features:
    ✅ 5-route pipeline (rag / weather / mandi / weather+rag / mandi+rag)
    ✅ Persistent multi-session history (JSON files in data/history/)
    ✅ Sidebar: session list, load, delete, new chat
    ✅ State + Crop filter dropdowns (narrows FAISS search scope)
    ✅ ICAR source chunk viewer (expandable, with page/state/crop/intent)
    ✅ Route badge on every assistant message
    ✅ Quick-prompt buttons
    ✅ Chat export as .txt download
    ✅ Live stats bar (messages, chunks used, route)
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import streamlit as st
from datetime import datetime

from backend.main import run
from utils.history_manager import (
    new_session, load_session, save_session,
    list_sessions, delete_session,
    format_timestamp,
)

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Krishi Mitra — Agri AI",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* ── global ── */
html, body, [data-testid="stAppViewContainer"] { background: #f7f5f0; }
[data-testid="stSidebar"] { background: #162916; }
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] small { color: #d4e8d4 !important; }
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 { color: #a8d5a8 !important; }

/* sidebar buttons */
[data-testid="stSidebar"] .stButton button {
    background: #1f3d1f !important;
    color: #d4e8d4 !important;
    border: 1px solid #2e5c2e !important;
    border-radius: 8px;
    text-align: left;
    font-size: 13px;
    padding: 6px 10px;
    width: 100%;
    margin-bottom: 3px;
    white-space: normal;
    word-break: break-word;
}
[data-testid="stSidebar"] .stButton button:hover {
    background: #2e5c2e !important;
    border-color: #4a8c4a !important;
}

/* route badges */
.badge {
    display: inline-block;
    padding: 2px 11px;
    border-radius: 99px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: .6px;
    margin-bottom: 7px;
    text-transform: uppercase;
}
.badge-rag         { background:#d4edda; color:#155724; }
.badge-weather     { background:#fff3cd; color:#7d5a00; }
.badge-mandi       { background:#cce5ff; color:#003d7a; }
.badge-weather-rag { background:#e8d8f8; color:#4a2080; }
.badge-mandi-rag   { background:#ffe5d0; color:#7a3000; }

/* chunk cards */
.chunk-card {
    background:#fff9f2;
    border-left: 3px solid #6a9e3e;
    padding: 8px 12px;
    border-radius: 5px;
    font-size: 13px;
    margin-bottom: 8px;
    line-height: 1.5;
}
.chunk-meta {
    font-size: 11px;
    color: #777;
    margin-bottom: 4px;
    font-family: monospace;
}

/* active session highlight */
.session-active button {
    background: #2e5c2e !important;
    border-color: #6ab06a !important;
    font-weight: 600 !important;
}

/* divider style */
hr { border-color: #2e5c2e33; }
</style>
""", unsafe_allow_html=True)


# ── Session state bootstrap ───────────────────────────────────────────────────
def _init():
    if "session_id" not in st.session_state:
        st.session_state.session_id = new_session()
    if "messages" not in st.session_state:
        saved = load_session(st.session_state.session_id)
        st.session_state.messages = saved.get("messages", [])
    if "last_meta" not in st.session_state:
        st.session_state.last_meta = {}
    if "state_filter" not in st.session_state:
        st.session_state.state_filter = ""
    if "crop_filter" not in st.session_state:
        st.session_state.crop_filter = ""
    if "prefill" not in st.session_state:
        st.session_state.prefill = ""

_init()


# ── Badge HTML ────────────────────────────────────────────────────────────────
def _badge(r: str) -> str:
    cls   = "badge-" + r.replace("+", "-")
    label = r.replace("+", " + ").upper()
    return f'<span class="badge {cls}">{label}</span>'


# ── Chunk card HTML ───────────────────────────────────────────────────────────
def _chunk_card(c: dict, i: int) -> str:
    preview = c.get("content", "")[:360].replace("<", "&lt;").replace(">", "&gt;")
    return (
        f'<div class="chunk-card">'
        f'<div class="chunk-meta">#{i} · Page {c.get("page","?")} · '
        f'{c.get("state","?")} · {c.get("section","?")} · '
        f'{c.get("crop","?")} · {c.get("intent","?")} · '
        f'score {c.get("score",0):.3f}</div>'
        f'{preview}…'
        f'</div>'
    )


# ══════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.markdown("## 🌾 Krishi Mitra")
    st.caption("ICAR Kharif Advisory 2025 · Groq LLaMA3-70b")
    st.divider()

    # ── New chat ──────────────────────────────────────────────────────────────
    if st.button("＋  New Chat", use_container_width=True):
        save_session(st.session_state.session_id, st.session_state.messages)
        st.session_state.session_id = new_session()
        st.session_state.messages   = []
        st.session_state.last_meta  = {}
        st.rerun()

    st.divider()

    # ── Chat history list ─────────────────────────────────────────────────────
    st.markdown("**💬 Chat History**")
    all_sessions = list_sessions()

    if not all_sessions:
        st.caption("No saved chats yet.")

    for s in all_sessions[:15]:
        is_active = s["id"] == st.session_state.session_id
        label     = s["title"][:30] + ("…" if len(s["title"]) > 30 else "")
        ts        = format_timestamp(s["updated_at"])
        n         = s["msg_count"]
        btn_label = f"{'▶ ' if is_active else ''}{label}\n{ts} · {n} msgs"

        col_btn, col_del = st.columns([5, 1])
        with col_btn:
            if st.button(btn_label, key=f"s_{s['id']}", use_container_width=True):
                if not is_active:
                    save_session(st.session_state.session_id, st.session_state.messages)
                    loaded = load_session(s["id"])
                    st.session_state.session_id = s["id"]
                    st.session_state.messages   = loaded.get("messages", [])
                    st.session_state.last_meta  = {}
                    st.rerun()
        with col_del:
            if st.button("🗑", key=f"d_{s['id']}", help="Delete this chat"):
                delete_session(s["id"])
                if is_active:
                    st.session_state.session_id = new_session()
                    st.session_state.messages   = []
                    st.session_state.last_meta  = {}
                st.rerun()

    st.divider()

    # ── Search filters ────────────────────────────────────────────────────────
    st.markdown("**🔍 FAISS Filters**")
    st.caption("Narrow the knowledge base search scope.")

    STATES = [
        "", "Andaman And Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh",
        "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
        "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Ladakh",
        "Lakshadweep", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya",
        "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim",
        "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand",
        "West Bengal",
    ]
    CROPS = [
        "", "Rice", "Wheat", "Maize", "Cotton", "Sugarcane", "Mustard",
        "Groundnut", "Soybean", "Potato", "Onion", "Tomato", "Arhar",
        "Moong", "Urad", "Bajra", "Jowar", "Sorghum", "Sunflower",
        "Turmeric", "Ginger", "Garlic", "Chilli", "Brinjal", "Pea",
        "Mango", "Banana", "Coconut", "Tea", "Coffee", "Rubber",
        "Cardamom", "Oat", "Cabbage", "Cauliflower", "Spinach", "Okra",
    ]

    cur_state = st.session_state.state_filter
    cur_crop  = st.session_state.crop_filter

    st.session_state.state_filter = st.selectbox(
        "State", STATES,
        index=STATES.index(cur_state) if cur_state in STATES else 0,
    )
    st.session_state.crop_filter = st.selectbox(
        "Crop", CROPS,
        index=CROPS.index(cur_crop) if cur_crop in CROPS else 0,
    )

    if st.session_state.state_filter or st.session_state.crop_filter:
        if st.button("✕ Clear filters", use_container_width=True):
            st.session_state.state_filter = ""
            st.session_state.crop_filter  = ""
            st.rerun()

    st.divider()

    # ── Quick prompts ─────────────────────────────────────────────────────────
    st.markdown("**⚡ Quick Prompts**")
    QUICK = [
        "Best rice varieties for Andhra Pradesh kharif?",
        "Fertilizer schedule for wheat in Punjab",
        "Cotton pest management in Maharashtra",
        "Weather in Hyderabad today",
        "Mandi price of wheat in Punjab today",
        "Weather in Lucknow — is it safe to spray on sugarcane?",
        "Potato blight management in Bihar",
        "Mustard mandi price Rajasthan",
        "Coconut pest control in Kerala",
        "Maize disease management in Karnataka",
    ]
    for q in QUICK:
        if st.button(q, key=f"qp_{q[:25]}", use_container_width=True):
            st.session_state.prefill = q
            st.rerun()

    st.divider()

    # ── Route legend ──────────────────────────────────────────────────────────
    st.markdown("**🗺️ Route Legend**")
    for r, desc in [
        ("rag",         "ICAR PDF advisory"),
        ("weather",     "Live weather"),
        ("mandi",       "Agmarknet prices"),
        ("weather-rag", "Weather + ICAR"),
        ("mandi-rag",   "Prices + ICAR"),
    ]:
        st.markdown(
            f'<span class="badge badge-{r}">{r.upper()}</span>&nbsp;{desc}',
            unsafe_allow_html=True,
        )


# ══════════════════════════════════════════════════════════════════════════════
# MAIN AREA
# ══════════════════════════════════════════════════════════════════════════════
st.title("🌾 Krishi Mitra — Agricultural AI Advisor")
st.caption(
    "Ask about crop advisory (ICAR 2025), live weather, or mandi prices. "
    "Powered by Groq LLaMA3-70b + FAISS semantic search."
)

# ── Stats bar ─────────────────────────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
c1.metric("Messages",       len(st.session_state.messages))
c2.metric("Session ID",     st.session_state.session_id)
c3.metric("Chunks Used",    st.session_state.last_meta.get("chunks_used", "—"))
c4.metric("Last Route",     st.session_state.last_meta.get("route", "—").upper())
st.divider()

# ── Render chat history ───────────────────────────────────────────────────────
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        # Badge + content
        if msg["role"] == "assistant":
            route_tag = msg.get("meta", {}).get("route", "rag")
            st.markdown(_badge(route_tag), unsafe_allow_html=True)
        st.markdown(msg["content"])

        # Source chunks expander (only for assistant messages with chunks)
        if msg["role"] == "assistant":
            chunks = msg.get("source_chunks", [])
            if chunks:
                with st.expander(f"📄 {len(chunks)} ICAR source chunks"):
                    for i, c in enumerate(chunks, 1):
                        st.markdown(_chunk_card(c, i), unsafe_allow_html=True)

# ── Chat input ────────────────────────────────────────────────────────────────
prefill    = st.session_state.prefill
if prefill:
    st.session_state.prefill = ""

user_input = st.chat_input("Ask about crops, weather, or mandi prices…") or prefill

if user_input:
    # ── Show user message ─────────────────────────────────────────────────────
    with st.chat_message("user"):
        st.markdown(user_input)

    # Append user message
    user_msg = {
        "role":      "user",
        "content":   user_input,
        "timestamp": datetime.now().isoformat(),
    }
    st.session_state.messages.append(user_msg)

    # ── Build LLM-safe history (role + content only) ──────────────────────────
    llm_history = [
        {"role": m["role"], "content": m["content"]}
        for m in st.session_state.messages[:-1]   # exclude current user msg
    ]

    # ── Run pipeline ──────────────────────────────────────────────────────────
    with st.chat_message("assistant"):
        with st.spinner("🌾 Thinking…"):
            answer, route_taken, meta = run(
                query      = user_input,
                history    = llm_history,
                state_hint = st.session_state.state_filter or None,
                crop_hint  = st.session_state.crop_filter  or None,
            )

        # Render badge + answer
        st.markdown(_badge(route_taken), unsafe_allow_html=True)
        st.markdown(answer)

        # Source chunks
        source_chunks = meta.get("source_chunks", [])
        if source_chunks and route_taken in ("rag", "weather+rag", "mandi+rag"):
            with st.expander(f"📄 {len(source_chunks)} ICAR source chunks"):
                for i, c in enumerate(source_chunks, 1):
                    st.markdown(_chunk_card(c, i), unsafe_allow_html=True)

    # ── Save assistant message ────────────────────────────────────────────────
    safe_meta = {
        k: v for k, v in meta.items()
        if k not in ("source_chunks", "weather", "mandi")
        and isinstance(v, (str, int, float, bool, type(None)))
    }
    asst_msg = {
        "role":          "assistant",
        "content":       answer,
        "timestamp":     datetime.now().isoformat(),
        "meta":          safe_meta,
        "source_chunks": source_chunks,
    }
    st.session_state.messages.append(asst_msg)
    st.session_state.last_meta = meta

    # ── Persist to disk ───────────────────────────────────────────────────────
    # Strip source_chunks before saving (too large / not needed on reload)
    msgs_to_save = []
    for m in st.session_state.messages:
        entry = {k: v for k, v in m.items() if k != "source_chunks"}
        msgs_to_save.append(entry)
    save_session(st.session_state.session_id, msgs_to_save)

    st.rerun()

# ── Footer: export + clear ────────────────────────────────────────────────────
if st.session_state.messages:
    st.divider()
    col_exp, col_clr = st.columns([1, 1])

    with col_exp:
        lines = []
        for m in st.session_state.messages:
            role = "You" if m["role"] == "user" else "Krishi Mitra"
            ts   = format_timestamp(m.get("timestamp", ""))
            route_info = ""
            if m["role"] == "assistant":
                r = m.get("meta", {}).get("route", "")
                if r:
                    route_info = f" [{r.upper()}]"
            lines.append(f"[{ts}]{route_info} {role}:\n{m['content']}\n")
        export_text = "\n".join(lines)
        st.download_button(
            "⬇️ Export Chat",
            data      = export_text,
            file_name = f"krishi_mitra_{st.session_state.session_id}.txt",
            mime      = "text/plain",
            use_container_width=True,
        )

    with col_clr:
        if st.button("🗑️ Clear This Chat", use_container_width=True):
            st.session_state.messages  = []
            st.session_state.last_meta = {}
            save_session(st.session_state.session_id, [])
            st.rerun()
